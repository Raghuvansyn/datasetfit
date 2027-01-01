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


def model_message(content=None, *, tool=None, code=None, arguments=None):
    message = {"content": json.dumps(content) if content is not None else None}
    if tool:
        message["tool_calls"] = [{"id": "synthetic_" + tool, "type": "function",
                                  "function": {"name": tool, "arguments": json.dumps(arguments if arguments is not None else {"code": code})}}]
    return {"choices": [{"message": message}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}


def proposal(route):
    body = {"query": "synthetic population data"} if route == EXA else {"url": "https://example.org/synthetic-data"}
    return "async () => await produck.call(" + json.dumps({"route_id": route, "body": body}) + ")"


def discovery(*, backend="api"):
    if backend == "codex":
        return model_message(tool="search", code="async () => await produck.getRoute(" + json.dumps(EXA) + ")")
    return model_message(tool="search", arguments={"route_id": EXA})


def execute(route, *, backend="api"):
    return model_message(tool="execute", code=proposal(route)) if backend == "codex" else model_message(tool="execute", arguments=parse_call(proposal(route)))


def result(value):
    payload = {"isError": False, "structuredContent": {"error": None, "result": value}}
    return SimpleNamespace(is_error=False, model_dump=lambda **kwargs: copy.deepcopy(payload))


def metadata(route):
    return result({"routeId": route, "method": "POST", "auth_policy": "instant", "auth_status": "instant"})


def receipt(route, status):
    return result({"route_id": route, "status": status, "headers": {}, "body": {"synthetic": True},
                   "body_truncated": False, "latency_ms": 1})


class OfflineLiveRecoveryTests(unittest.TestCase):
    def exercise(self, responses, transport, *, expect_failure=False, budget=None, backend="api", model_steps=None):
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
            captured.append(copy.deepcopy({"messages": messages, "tools": tools,
                                           "json_mode": config.get("model_json_mode", False)}))
            if len(captured) == 1:
                self.assertEqual(tools, [])
                self.assertEqual(client.call_tool.await_count, 0)
            response = next(response_iterator)
            if isinstance(response, BaseException):
                raise response
            return response

        addresses = [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))]
        def resolve(host, *args, **kwargs):
            if host == "127.0.0.1":
                return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", 80))]
            return addresses
        with patch("mcp.Client", return_value=client), \
             patch.object(gateway, "configuration", return_value={**CONFIG, "model_backend": backend, "codex_bin": sys.executable}), \
             patch.object(gateway, "request_model", side_effect=scripted_model) as model, \
             patch.object(gateway, "MAX_MCP_CALLS", gateway.MAX_MCP_CALLS if budget is None else budget), \
             patch.object(gateway, "MAX_MODEL_STEPS", gateway.MAX_MODEL_STEPS if model_steps is None else model_steps), \
             patch("socket.getaddrinfo", side_effect=resolve), \
             patch("engine.fetch_public", return_value={"body": SAMPLE, "truncated": False}) as fetch:
            if expect_failure:
                pattern = expect_failure if isinstance(expect_failure, str) else "successful discovery-and-execution sequence was not established"
                with self.assertRaisesRegex(ValueError, pattern):
                    asyncio.run(gateway.live_run(run, copy.deepcopy(BRIEF)))
            else:
                asyncio.run(gateway.live_run(run, copy.deepcopy(BRIEF)))
        self.assertEqual(model.await_count, run["usage"]["model_calls"])
        self.assertEqual(client.call_tool.await_count, run["usage"]["mcp_calls"])
        self.assertLessEqual(model.await_count, gateway.MAX_MODEL_STEPS + 1)  # Separate interpretation call.
        self.assertLessEqual(client.call_tool.await_count, gateway.MAX_MCP_CALLS if budget is None else budget)
        self.assertEqual(run["analysis_contract"]["source"], "model_inferred")
        first_research = next(item for item in captured if item["tools"])
        interpreted_brief = json.loads(first_research["messages"][1]["content"])
        self.assertEqual(interpreted_brief["analysis_contract"], run["analysis_contract"])
        return run, client, fetch, captured

    def test_rejected_search_recovers_with_typed_query_without_weakening_execute_checks(self):
        responses = [model_message(CONTRACT),
                     model_message(tool="search", arguments={"code": "PRIVATE_SENTINEL"}),
                     model_message(tool="search", arguments={"query": "fetch and process public datasets", "provider": "exa"}),
                     execute(EXA), model_message(FINAL)]
        run, client, fetch, captured = self.exercise(responses, [metadata(EXA), metadata(EXA), receipt(EXA, 200)])
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["usage"]["model_calls"], 5)
        self.assertEqual(run["usage"]["mcp_calls"], 3)
        calls = client.call_tool.await_args_list
        self.assertEqual(calls[0].args, ("search", {"code": 'async () => await produck.search("fetch and process public datasets", {"limit": 3, "provider": "exa"})'}))
        self.assertEqual(calls[1].args, ("search", {"code": 'async () => await produck.getRoute("exa:post:/search")'}))
        self.assertEqual(parse_call(calls[2].args[1]["code"])["route_id"], EXA)
        rejected = [item for item in run["events"] if item["tool"] == "search/arguments"]
        self.assertEqual(len(rejected), 1)
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(run["events"]))
        fetch.assert_called_once()

    def test_rejections_are_visible_and_cannot_authorize_execution(self):
        responses = [model_message(CONTRACT),
                     model_message(tool="PRIVATE_UNKNOWN_TOOL", arguments={}),
                     execute(EXA),
                     model_message(tool="search", arguments={"query": "public", "headers": {"Authorization": "PRIVATE_SENTINEL"}}),
                     model_message(FINAL)]
        run, client, fetch, _ = self.exercise(responses, [], expect_failure=True)
        client.call_tool.assert_not_awaited()
        fetch.assert_not_called()
        self.assertEqual(run["usage"]["mcp_calls"], 0)
        self.assertEqual(run["service_receipts"], [])
        categories = {item["tool"] for item in run["events"]}
        self.assertTrue({"planner/unknown_tool", "execute/discovery_required", "search/arguments"}.issubset(categories))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(run["events"]))
        self.assertNotIn("PRIVATE_UNKNOWN_TOOL", json.dumps(run["events"]))

    def test_contract_retry_shortens_research_and_preserves_final_within_eight_requests(self):
        error = gateway.ModelServiceError("model_unavailable", "Safe transient failure", retryable=True, provider_status=503)
        responses = [error, model_message(CONTRACT), discovery(), execute(EXA),
                     discovery(), discovery(), discovery(), model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 200), metadata(EXA), metadata(EXA), metadata(EXA)]
        with patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
            run, client, fetch, captured = self.exercise(responses, transport)
        self.assertEqual(run["usage"]["model_calls"], 8)
        self.assertEqual(run["usage"]["model_retries"], 1)
        self.assertEqual(len(captured), 8)
        self.assertTrue(captured[-1]["json_mode"])
        self.assertEqual(captured[-1]["tools"], [])
        self.assertIn("final planning round", captured[-1]["messages"][-1]["content"])
        self.assertIn("5 tool-capable turns", captured[2]["messages"][-1]["content"])
        self.assertIsNone(run["usage"]["total_tokens"])
        self.assertEqual(run["usage"]["mcp_calls"], 6)
        self.assertEqual(run["status"], "completed")
        sleep.assert_awaited_once_with(1)

    def test_final_server_error_uses_reserved_eighth_request_and_preserves_samples(self):
        error = gateway.ModelServiceError("model_unavailable", "Safe final response failure", retryable=True, provider_status=503)
        responses = [model_message(CONTRACT), discovery(), execute(EXA), discovery(), execute(FIRECRAWL),
                     discovery(), error, model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 200), metadata(EXA),
                     metadata(FIRECRAWL), receipt(FIRECRAWL, 200), metadata(EXA)]
        with patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
            run, client, fetch, captured = self.exercise(responses, transport)
        self.assertEqual(run["usage"]["model_calls"], 8)
        self.assertEqual(run["usage"]["model_retries"], 1)
        self.assertEqual(len(captured), 8)
        self.assertEqual([item["tools"] for item in captured[-2:]], [[], []])
        self.assertTrue(all(item["json_mode"] for item in captured[-2:]))
        self.assertIn("5 tool-capable turns", captured[1]["messages"][-1]["content"])
        self.assertIn("reserved for a temporary model-server-error retry", captured[1]["messages"][-1]["content"])
        self.assertEqual(run["usage"]["verified_provider_ids"], ["exa", "firecrawl"])
        self.assertEqual(run["usage"]["mcp_calls"], 7)
        self.assertEqual(run["candidates"][0]["sample_row_count"], 2)
        self.assertEqual(run["status"], "completed")
        self.assertIsNone(run["usage"]["total_tokens"])
        fetch.assert_called_once()
        sleep.assert_awaited_once_with(1)

    def test_without_server_error_final_response_is_seventh_and_eighth_is_unused(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA), discovery(), discovery(),
                     discovery(), model_message(FINAL)]
        transport = [metadata(EXA), metadata(EXA), receipt(EXA, 200), metadata(EXA), metadata(EXA), metadata(EXA)]
        run, _, _, captured = self.exercise(responses, transport)
        self.assertEqual(run["usage"]["model_calls"], 7)
        self.assertEqual(run["usage"].get("model_retries", 0), 0)
        self.assertEqual(len(captured), 7)
        self.assertEqual(captured[-1]["tools"], [])
        self.assertTrue(captured[-1]["json_mode"])

    def test_json_mode_is_used_for_contract_and_tool_free_final_round_only(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA), model_message(FINAL)]
        run, client, fetch, captured = self.exercise(responses, [metadata(EXA), metadata(EXA), receipt(EXA, 200)], model_steps=3)
        self.assertEqual(run["usage"]["model_calls"], 4)
        self.assertEqual([item["json_mode"] for item in captured], [True, False, False, True])
        self.assertEqual([bool(item["tools"]) for item in captured], [False, True, True, False])
        self.assertIn("Remaining MCP calls: 12", captured[1]["messages"][-1]["content"])
        self.assertIn("Remaining MCP calls: 11", captured[2]["messages"][-1]["content"])
        self.assertIn("tool-free final round", captured[2]["messages"][-1]["content"])
        self.assertIn("final planning round", captured[-1]["messages"][-1]["content"])
        self.assertEqual(client.call_tool.await_count, 3)

    def test_unexpected_final_round_tool_call_is_never_dispatched(self):
        responses = [model_message(CONTRACT), discovery(), execute(EXA)]
        run, client, fetch, captured = self.exercise(responses, [metadata(EXA)], model_steps=2,
            expect_failure="The final planning round cannot execute tools")
        self.assertTrue(captured[-1]["json_mode"])
        self.assertEqual(captured[-1]["tools"], [])
        self.assertEqual(client.call_tool.await_count, 1)
        self.assertEqual(run["service_receipts"], [])
        fetch.assert_not_called()

    def test_public_summary_uses_inspected_results_instead_of_confident_model_claims(self):
        claim = copy.deepcopy(FINAL)
        claim["summary"] = "UNSUPPORTED_MODEL_CLAIM: Every requirement is verified and the entire dataset is ready."
        wrong_contract = copy.deepcopy(CONTRACT)
        wrong_contract["fields"][0]["columns"] = ["not_in_the_sample"]
        responses = [model_message(wrong_contract), discovery(), execute(EXA), model_message(claim)]
        run, _, _, _ = self.exercise(responses, [metadata(EXA), metadata(EXA), receipt(EXA, 200)])
        self.assertEqual(run["candidates"][0]["fit"], "reject")
        self.assertNotIn("UNSUPPORTED_MODEL_CLAIM", run["summary"])
        self.assertNotIn("entire dataset is ready", run["summary"])
        self.assertIn("Inspected 2 rows across 1 of 1 candidate samples", run["summary"])
        self.assertIn("1 rejected", run["summary"])
        self.assertIn("1 provider(s): exa", run["summary"])
        self.assertIn("Cross-service corroboration was not established", run["summary"])
        self.assertIn("remain unverified", run["summary"])

    def test_summary_does_not_count_failed_receipts_or_invent_uninspected_rows(self):
        run = {"candidates": [{"fit": "unknown", "sample_rows": []}],
               "service_receipts": [{"provider_id": "exa", "succeeded": False}]}
        summary = gateway.observation_summary(run)
        self.assertIn("Inspected 0 rows across 0 of 1 candidate samples", summary)
        self.assertIn("1 unknown", summary)
        self.assertIn("0 provider(s)", summary)
        self.assertNotIn(": exa", summary)
        self.assertIn("no row-level evidence", summary)

    def test_phase_guidance_reserves_discovery_and_execution_without_extra_calls(self):
        early = gateway.planning_guidance(0, 0, set())
        verification = gateway.planning_guidance(gateway.MAX_MODEL_STEPS - 3, 5, {"exa"})
        last = gateway.planning_guidance(gateway.MAX_MODEL_STEPS - 2, 7, {"exa"})
        self.assertIn("not the dataset name", early)
        self.assertIn("two tool-capable turns", early)
        self.assertIn("2 tool-capable turns", verification)
        self.assertIn("scrape a public webpage to markdown", verification)
        self.assertIn("execute the discovered permitted route next turn", verification)
        self.assertIn("do not start discovery", last)
        self.assertIn("Never make a call merely for service counts", last)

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
        # The planner sees a structured adapter, but actual MCP execution remains
        # the independently verified, application-constructed code call.
        definitions = {item["function"]["name"]: item["function"] for item in captured[1]["tools"]}
        self.assertEqual(set(definitions["execute"]["parameters"]["properties"]), {"route_id", "path_params", "query", "body"})
        self.assertEqual(set(definitions["search"]["parameters"]["properties"]), {"query", "provider", "limit", "route_id"})
        self.assertIn("Synthetic tool definition", definitions["search"]["description"])
        self.assertIn("Synthetic tool definition", definitions["execute"]["description"])
        for call in client.call_tool.await_args_list:
            self.assertEqual(set(call.args[1]), {"code"})
        self.assertEqual([call.args[0] for call in client.call_tool.await_args_list],
                         ["search", "search", "execute", "execute", "search", "execute"])

    def test_structured_execute_cannot_bypass_policy_or_metadata_checks(self):
        cases = [
            ({"route_id": EXA, "headers": {"Authorization": "FAKE"}, "body": {"query": "public data"}}, []),
            ({"route_id": EXA, "body": {"query": "public data", "api_key": "FAKE"}}, [metadata(EXA)]),
            ({"route_id": FIRECRAWL, "body": {"url": "http://127.0.0.1/private"}}, [metadata(FIRECRAWL)]),
            ({"route_id": "github:post:/repos/{owner}/{repo}/issues", "body": {"title": "forbidden write"}},
             [metadata("github:post:/repos/{owner}/{repo}/issues")]),
        ]
        for arguments, lookups in cases:
            with self.subTest(route=arguments["route_id"], fields=list(arguments)):
                responses = [model_message(CONTRACT), discovery(),
                             model_message(tool="execute", arguments=arguments), model_message(FINAL)]
                run, client, fetch, captured = self.exercise(responses, [metadata(EXA), *lookups], expect_failure=True)
                self.assertTrue(all(call.args[0] == "search" for call in client.call_tool.await_args_list))
                self.assertEqual(client.call_tool.await_count, 1 + len(lookups))
                self.assertEqual(run["service_receipts"], [])
                self.assertEqual(run["candidates"], [])
                fetch.assert_not_called()
                self.assertTrue(any(item["status"] == "error" for item in run["events"]))

    def test_codex_keeps_original_code_schema_and_controlled_transport(self):
        responses = [model_message(CONTRACT), discovery(backend="codex"), execute(EXA, backend="codex"), model_message(FINAL)]
        run, client, fetch, captured = self.exercise(responses, [metadata(EXA), metadata(EXA), receipt(EXA, 200)], backend="codex")
        self.assertEqual(run["status"], "completed")
        definitions = {item["function"]["name"]: item["function"] for item in captured[1]["tools"]}
        self.assertEqual(set(definitions["execute"]["parameters"]["properties"]), {"code"})
        self.assertEqual(set(definitions["search"]["parameters"]["properties"]), {"code"})
        self.assertEqual(definitions["execute"]["description"], "Synthetic tool definition")
        self.assertEqual(captured[1]["messages"][0]["content"], gateway.SYSTEM)
        self.assertEqual(parse_call(client.call_tool.await_args_list[-1].args[1]["code"])["route_id"], EXA)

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
