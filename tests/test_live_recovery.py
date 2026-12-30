"""Offline orchestration tests with synthetic results, not live-provider evidence.

Only the MCP/model transports, DNS, and sample download are mocked. Route
parsing, independent metadata checks, controlled dispatch, receipts, question
contracts, and sample validation run as application code.
"""
import asyncio
import copy
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import new_run
import mcp_gateway as gateway
from route_policy import parse_call


EXA = "exa:post:/search"
FIRECRAWL = "firecrawl:post:/scrape"
SOURCE = "https://example.org/synthetic-population.csv"
SAMPLE = b"year,country,population\n2024,India,100\n2025,India,110\n"
BRIEF = {"question": "Compare annual country population observations for India.",
         "required_columns": ["year", "country", "population"], "region": "India",
         "start_date": "2024-01-01", "end_date": "2025-12-31", "time_grain": "year", "mode": "live"}
CONTRACT = {"fields": [
    {"concept": "Population", "columns": ["population", "pop"], "kind": "number"},
    {"concept": "Country", "columns": ["country"], "kind": "text"},
    {"concept": "Year", "columns": ["year"], "kind": "date"}],
    "time_grain": "year", "date_columns": ["year"], "geography_columns": ["country"],
    "notes": ["Synthetic offline test; mappings do not establish meaning."]}
FINAL = {"summary": "Synthetic offline test findings; no real provider was contacted.", "candidates": [{
    "name": "Synthetic population fixture", "url": SOURCE, "source_url": "https://example.org/synthetic-data",
    "format": "csv", "license": "Synthetic test fixture", "claims": "Invented only for an offline test.",
    "limitations": ["This fixture is not live research evidence."]}]}
CONFIG = {"produck": "FAKE_TEST_ROUTER_KEY", "model_key": "FAKE_TEST_MODEL_KEY",
          "model_name": "synthetic-test-model", "model_backend": "api"}


def model_message(content=None, *, tool=None, code=None):
    message = {"content": json.dumps(content) if content is not None else None}
    if tool:
        message["tool_calls"] = [{"id": "synthetic_" + tool, "type": "function",
                                  "function": {"name": tool, "arguments": json.dumps({"code": code})}}]
    return {"choices": [{"message": message}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}


def proposal(route):
    body = {"query": "synthetic population data"} if route == EXA else {"url": "https://example.org/synthetic-data"}
    return "async () => await produck.call(" + json.dumps({"route_id": route, "body": body}) + ")"


def discovery():
    return model_message(tool="search", code="async () => await produck.getRoute(" + json.dumps(EXA) + ")")


def execute(route):
    return model_message(tool="execute", code=proposal(route))


def result(value):
    payload = {"isError": False, "structuredContent": {"error": None, "result": value}}
    return SimpleNamespace(is_error=False, model_dump=lambda **kwargs: copy.deepcopy(payload))


def metadata(route):
    return result({"routeId": route, "method": "POST", "auth_policy": "instant", "auth_status": "instant"})


def receipt(route, status):
    return result({"route_id": route, "status": status, "headers": {}, "body": {"synthetic": True},
                   "body_truncated": False, "latency_ms": 1})


class OfflineLiveRecoveryTests(unittest.TestCase):
    def exercise(self, responses, transport, *, expect_failure=False, budget=None):
        run = new_run(copy.deepcopy(BRIEF))
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.list_tools.return_value = SimpleNamespace(next_cursor=None, tools=[
            SimpleNamespace(name=name, description="Synthetic tool definition", input_schema={
                "type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]})
            for name in ("search", "execute")])
        client.call_tool.side_effect = transport
        captured = []
        response_iterator = iter(responses)

        async def scripted_model(config, messages, tools):
            captured.append(copy.deepcopy({"messages": messages, "tools": tools}))
            if len(captured) == 1:
                self.assertEqual(tools, [])
                self.assertEqual(client.call_tool.await_count, 0)
            return next(response_iterator)

        addresses = [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))]
        with patch("mcp.Client", return_value=client), \
             patch.object(gateway, "configuration", return_value=CONFIG), \
             patch.object(gateway, "request_model", side_effect=scripted_model) as model, \
             patch.object(gateway, "MAX_MCP_CALLS", gateway.MAX_MCP_CALLS if budget is None else budget), \
             patch("socket.getaddrinfo", return_value=addresses), \
             patch("engine.fetch_public", return_value={"body": SAMPLE, "truncated": False}) as fetch:
            if expect_failure:
                with self.assertRaisesRegex(ValueError, "successful discovery-and-execution sequence was not established"):
                    asyncio.run(gateway.live_run(run, copy.deepcopy(BRIEF)))
            else:
                asyncio.run(gateway.live_run(run, copy.deepcopy(BRIEF)))
        self.assertEqual(model.await_count, run["usage"]["model_calls"])
        self.assertEqual(client.call_tool.await_count, run["usage"]["mcp_calls"])
        self.assertLessEqual(model.await_count, gateway.MAX_MODEL_STEPS + 1)  # Separate interpretation call.
        self.assertLessEqual(client.call_tool.await_count, gateway.MAX_MCP_CALLS if budget is None else budget)
        self.assertEqual(run["analysis_contract"]["source"], "model_inferred")
        interpreted_brief = json.loads(captured[1]["messages"][1]["content"])
        self.assertEqual(interpreted_brief["analysis_contract"], run["analysis_contract"])
        return run, client, fetch, captured

    def test_provider_failure_is_preserved_then_recovery_validates_two_providers_and_sample(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA), execute(EXA), execute(FIRECRAWL), model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 502), receipt(EXA, 200),
                     metadata(FIRECRAWL), receipt(FIRECRAWL, 200)]
        run, client, fetch, captured = self.exercise(responses, transport)
        self.assertEqual(run["status"], "completed")
        self.assertEqual([item["http_status"] for item in run["service_receipts"]], [502, 200, 200])
        self.assertEqual([item["succeeded"] for item in run["service_receipts"]], [False, True, True])
        self.assertEqual(run["usage"]["verified_provider_ids"], ["exa", "firecrawl"])
        self.assertTrue(run["usage"]["multi_service_verified"])
        self.assertEqual(run["usage"]["model_calls"], 6)
        self.assertEqual(run["usage"]["mcp_calls"], 6)
        self.assertEqual(run["usage"]["sample_fetches"], 1)
        self.assertEqual(run["usage"]["total_tokens"], 72)
        self.assertTrue(run["usage"]["token_usage_complete"])
        fetch.assert_called_once_with(SOURCE)
        self.assertEqual(run["candidates"][0]["sample_row_count"], 2)
        self.assertEqual(run["candidates"][0]["sample_rows"][1]["population"], "110")
        self.assertEqual(run["candidates"][0]["fit"], "partial")
        inferred = [item for item in run["candidates"][0]["checks"] if item["name"].startswith("Question requirement:")]
        self.assertEqual(len(inferred), 3)
        self.assertTrue(all(item["status"] == "pass" for item in inferred))
        research = [item for item in run["events"] if item["stage"] == "research"]
        self.assertEqual([item["status"] for item in research], ["error", "ok", "ok"])
        # The failed result reaches the planner; subsequent success does not erase it.
        failed_tool = [item for item in captured[3]["messages"] if item["role"] == "tool"][-1]
        self.assertEqual(json.loads(failed_tool["content"])["result"]["status"], 502)
        dispatched = [parse_call(call.args[1]["code"]) for call in client.call_tool.await_args_list if call.args[0] == "execute"]
        self.assertEqual([item["route_id"] for item in dispatched], [EXA, EXA, FIRECRAWL])
        self.assertEqual(dispatched[-1]["body"]["formats"], ["markdown"])
        self.assertTrue(dispatched[-1]["body"]["onlyMainContent"])

    def test_all_provider_failures_cannot_promote_model_claims_into_candidates(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA), execute(FIRECRAWL), model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 502), metadata(FIRECRAWL), receipt(FIRECRAWL, 503)]
        run, client, fetch, _ = self.exercise(responses, transport, expect_failure=True)
        self.assertEqual(run["candidates"], [])
        self.assertEqual(run["summary"], "")
        self.assertEqual([item["http_status"] for item in run["service_receipts"]], [502, 503])
        self.assertFalse(any(item["succeeded"] for item in run["service_receipts"]))
        self.assertEqual(run["usage"]["verified_provider_ids"], [])
        self.assertFalse(run["usage"]["multi_service_verified"])
        self.assertEqual(run["usage"]["sample_fetches"], 0)
        fetch.assert_not_called()
        self.assertEqual(client.call_tool.await_count, 5)

    def test_insufficient_budget_prevents_lookup_and_execution_as_a_pair(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA), execute(FIRECRAWL), model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 502)]
        run, client, fetch, captured = self.exercise(responses, transport, expect_failure=True, budget=4)
        self.assertEqual(run["usage"]["mcp_calls"], 3)
        self.assertEqual(len(run["service_receipts"]), 1)
        self.assertTrue(all(FIRECRAWL not in call.args[1]["code"] for call in client.call_tool.await_args_list))
        tool_feedback = [item for item in captured[-1]["messages"] if item["role"] == "tool"][-1]["content"]
        self.assertIn("insufficient budget for route verification and execution", tool_feedback)
        self.assertEqual(run["candidates"], [])
        fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
