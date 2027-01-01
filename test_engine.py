import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from engine import FIXTURES, make_loader, new_run, parse_sample, run_demo, validate_candidate
from safe_fetch import FetchError, public_target
from mcp_gateway import acceptable_code, live_run, record_usage, redact


REQUEST = {"question": "Can I compare temperature and population?", "region": "Delhi", "start_date": "2024-01-01", "end_date": "2024-12-31", "required_columns": ["date", "population"], "mode": "demo"}


class EngineTests(unittest.TestCase):
    def test_missing_column_rejects_sample_without_inventing_data(self):
        raw = FIXTURES[1]
        result = validate_candidate(raw, REQUEST, {"body": raw["body"]})
        self.assertEqual(result["fit"], "reject")
        self.assertNotIn("population", result["columns"])
        self.assertTrue(any(check["name"] == "Required columns" and check["status"] == "reject" for check in result["checks"]))

    def test_html_and_truncated_json_rejected(self):
        for body, kind, truncated in [(b"<html>error</html>", "csv", False), (b'[{"a":1}]', "json", True)]:
            with self.assertRaises(FetchError):
                parse_sample(body, kind, truncated)

    def test_private_and_mixed_dns_addresses_blocked(self):
        for addresses in [["127.0.0.1"], ["93.184.216.34", "10.0.0.1"], ["169.254.169.254"]]:
            records = [(2, 1, 6, "", (address, 443)) for address in addresses]
            with patch("socket.getaddrinfo", return_value=records), self.assertRaises(FetchError):
                public_target("https://data.example.org/sample.csv")

    def test_demo_has_no_external_fetch_and_loader_is_executable(self):
        run = new_run(REQUEST)
        with patch("engine.fetch_public") as fetch:
            asyncio.run(run_demo(run, REQUEST))
            fetch.assert_not_called()
        self.assertEqual(run["mode"], "demo")
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["usage"]["mcp_calls"], 0)
        self.assertIsNone(run["usage"]["total_tokens"])
        compile(make_loader(run), "loader.py", "exec")

    def test_reported_usage_and_secret_redaction(self):
        run = new_run(REQUEST)
        record_usage(run, {"usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}})
        self.assertEqual(run["usage"]["total_tokens"], 16)
        record_usage(run, {})
        self.assertFalse(run["usage"]["token_usage_complete"])
        self.assertEqual(redact("a fake-router-key b fake-model-key", {"produck": "fake-router-key", "model_key": "fake-model-key"}), "a [REDACTED] b [REDACTED]")

    def test_general_runtime_code_is_not_accepted(self):
        self.assertFalse(acceptable_code("async () => { return fetch('https://example.org'); }"))
        self.assertFalse(acceptable_code("not a function"))

    def test_sample_checks_use_full_cell_values(self):
        body = json.dumps([{"name": "x" * 240 + "Delhi"}, {"name": "x" * 240 + "Mumbai"}]).encode()
        request = {**REQUEST, "required_columns": [], "start_date": "", "end_date": ""}
        result = validate_candidate({"name": "Long cells", "format": "json"}, request, {"body": body})
        duplicate = next(check for check in result["checks"] if check["name"] == "Duplicate rows")
        geography = next(check for check in result["checks"] if check["name"] == "Requested geography")
        self.assertEqual(duplicate["status"], "pass")
        self.assertEqual(geography["status"], "unknown")
        self.assertEqual(len(result["sample_rows"][0]["name"]), 240)

    def test_sparse_json_counts_missing_cells_across_union_columns(self):
        for records, expected in [([{"a": 1}, {"b": 2}], "2 of 4"),
                                  ([{"a": 0, "b": None}, {"b": False}], "2 of 4")]:
            with self.subTest(records=records):
                result = validate_candidate({"format": "json"}, REQUEST,
                                            {"body": json.dumps(records).encode()})
                check = next(item for item in result["checks"] if item["name"] == "Missing values")
                self.assertEqual(check["status"], "partial")
                self.assertTrue(check["detail"].startswith(expected))

    def test_failed_or_cancelled_model_attempt_marks_prior_usage_incomplete(self):
        first = {"usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
                 "choices": [{"message": {"tool_calls": [{"id": "lookup", "type": "function",
                     "function": {"name": "search", "arguments": json.dumps({"query": "public data"})}}]}}]}
        config = {"produck": "fake-router-key", "model_key": "fake-model-key", "model_name": "fake-model"}
        for failure in (RuntimeError("mock failure"), asyncio.CancelledError()):
            with self.subTest(failure=type(failure).__name__):
                run = new_run(REQUEST)
                client = AsyncMock()
                client.__aenter__.return_value = client
                client.list_tools.return_value = SimpleNamespace(next_cursor=None, tools=[
                    SimpleNamespace(name=name, description="Mock tool", input_schema={"type": "object",
                        "properties": {"code": {"type": "string"}}, "required": ["code"]})
                    for name in ("search", "execute")])
                client.call_tool.return_value = SimpleNamespace(is_error=False,
                                                               model_dump=lambda **kwargs: {"structuredContent": {}})
                with patch("mcp.Client", return_value=client), \
                     patch("mcp_gateway.prepare_contract", new=AsyncMock()), \
                     patch("mcp_gateway.configuration", return_value=config), \
                     patch("mcp_gateway.asyncio.to_thread", new=AsyncMock(side_effect=[first, failure])), \
                     self.assertRaises(type(failure)):
                    asyncio.run(live_run(run, REQUEST))
                self.assertEqual(run["usage"]["model_calls"], 2)
                self.assertEqual(run["usage"]["known_total_tokens"], 16)
                self.assertIsNone(run["usage"]["total_tokens"])
                self.assertFalse(run["usage"]["token_usage_complete"])


if __name__ == "__main__":
    unittest.main()
