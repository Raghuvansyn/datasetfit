"""Offline model transport checks; all credentials and responses are synthetic."""
import asyncio
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mcp_gateway as gateway
from engine import new_run


CONFIG = {"produck": "FAKE_ROUTER_SECRET", "model_key": "FAKE_MODEL_SECRET",
          "model_name": "synthetic-model", "model_base": "https://model.example/v1",
          "model_backend": "api"}
TOOLS = [{"type": "function", "function": {"name": "search", "description": "Synthetic tool",
          "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}}}]


class Response:
    def __init__(self, body):
        self.body = io.BytesIO(body)
        self.read_sizes = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def read(self, size):
        self.read_sizes.append(size)
        return self.body.read(size)


class ModelApiTests(unittest.TestCase):
    def test_transient_retry_is_counted_once_and_failed_usage_stays_unknown(self):
        async def scenario():
            run = new_run({"question": "Synthetic public research", "mode": "live"})
            failure = gateway.ModelServiceError("model_unavailable", "PRIVATE_DIAGNOSTIC", retryable=True, provider_status=503)
            success = {"choices": [{"message": {"content": "{}"}}],
                       "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}
            model = AsyncMock(side_effect=[failure, success, failure])
            with patch.object(gateway, "request_model", new=model), patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
                result = await gateway.counted_model_request(run, CONFIG, [], [], reserve_final=True)
                self.assertIs(result, success)
                self.assertEqual(run["usage"]["model_calls"], 2)
                self.assertEqual(run["usage"]["model_retries"], 1)
                self.assertIsNone(run["usage"]["total_tokens"])
                self.assertEqual(run["usage"]["known_total_tokens"], 12)
                self.assertFalse(run["usage"]["token_usage_complete"])
                with self.assertRaises(gateway.ModelServiceError):
                    await gateway.counted_model_request(run, CONFIG, [], [])
                self.assertEqual(model.await_count, 3)
                self.assertEqual(run["usage"]["model_calls"], 3)
                sleep.assert_awaited_once_with(1)
                self.assertEqual(len(run["events"]), 1)
                self.assertEqual(run["events"][0]["tool"], "model/retry")
                self.assertNotIn("PRIVATE_DIAGNOSTIC", json.dumps(run))
        asyncio.run(scenario())

    def test_rate_auth_network_and_non_retryable_failures_are_never_retried(self):
        async def scenario():
            for status, retryable in ((429, True), (401, False), (403, True), (404, True), (None, True), (503, False)):
                with self.subTest(status=status, retryable=retryable):
                    run = new_run({"question": "Synthetic public research", "mode": "live"})
                    error = gateway.ModelServiceError("synthetic", "Safe test failure", retryable=retryable, provider_status=status)
                    model = AsyncMock(side_effect=error)
                    with patch.object(gateway, "request_model", new=model), patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
                        with self.assertRaises(gateway.ModelServiceError):
                            await gateway.counted_model_request(run, CONFIG, [], [])
                    model.assert_awaited_once()
                    sleep.assert_not_awaited()
                    self.assertEqual(run["usage"]["model_calls"], 1)
                    self.assertEqual(run["usage"].get("model_retries", 0), 0)
                    self.assertIsNone(run["usage"]["total_tokens"])
        asyncio.run(scenario())

    def test_retry_never_spends_reserved_final_slot_or_exceeds_total_cap(self):
        async def scenario():
            run = new_run({"question": "Synthetic public research", "mode": "live"})
            run["usage"]["model_calls"] = gateway.MAX_MODEL_REQUESTS - 2
            error = gateway.ModelServiceError("model_unavailable", "Safe test failure", retryable=True, provider_status=502)
            success = {"choices": [{"message": {"content": "{}"}}]}
            model = AsyncMock(side_effect=[error, success])
            with patch.object(gateway, "request_model", new=model), patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
                with self.assertRaises(gateway.ModelServiceError):
                    await gateway.counted_model_request(run, CONFIG, [], [], reserve_final=True)
                # With two slots left, non-final research cannot spend the
                # separately reserved final-response and transient-retry slots.
                self.assertEqual(run["usage"]["model_calls"], gateway.MAX_MODEL_REQUESTS - 2)
                model.assert_not_awaited()
                sleep.assert_not_awaited()
                await gateway.counted_model_request(run, {**CONFIG, "model_json_mode": True}, [], [])
                with self.assertRaises(gateway.ModelServiceError) as caught:
                    await gateway.counted_model_request(run, CONFIG, [], [])
                self.assertEqual(caught.exception.code, "model_budget_exhausted")
                self.assertEqual(run["usage"]["model_calls"], gateway.MAX_MODEL_REQUESTS)
                self.assertEqual(model.await_count, 2)
                self.assertEqual(run["usage"]["model_retries"], 1)
                sleep.assert_awaited_once_with(1)
        asyncio.run(scenario())

    def test_cancellation_and_codex_errors_do_not_trigger_api_retry(self):
        async def scenario():
            for backend, error in (("api", asyncio.CancelledError()), ("codex", gateway.ModelServiceError("model_unavailable", "Safe test failure", retryable=True, provider_status=503))):
                run = new_run({"question": "Synthetic public research", "mode": "live"})
                with patch.object(gateway, "request_model", new=AsyncMock(side_effect=error)) as model, patch.object(gateway.asyncio, "sleep", new=AsyncMock()) as sleep:
                    with self.assertRaises(type(error)):
                        await gateway.counted_model_request(run, {**CONFIG, "model_backend": backend}, [], [])
                    model.assert_awaited_once()
                    sleep.assert_not_awaited()
                    self.assertIsNone(run["usage"]["total_tokens"])
        asyncio.run(scenario())

    def test_structured_execute_adapter_keeps_router_docs_and_uses_strict_json_parser(self):
        original = {"type": "function", "function": {"name": "execute", "description": "ORIGINAL_ROUTER_REFERENCE",
                    "parameters": {"type": "object", "properties": {"code": {"type": "string"}}}}}
        adapted = gateway.api_execute_tool(original)
        schema = adapted["function"]["parameters"]
        self.assertEqual(set(schema["properties"]), {"route_id", "path_params", "query", "body"})
        self.assertEqual(schema["required"], ["route_id"])
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("ORIGINAL_ROUTER_REFERENCE", adapted["function"]["description"])
        self.assertEqual(set(original["function"]["parameters"]["properties"]), {"code"})
        expected = {"route_id": "exa:post:/search", "body": {"query": "public data"}}
        self.assertEqual(gateway.parse_api_execute(json.dumps(expected)), expected)
        self.assertIn("structured JSON function arguments", gateway.API_SYSTEM)
        self.assertNotIn("code MUST be exactly", gateway.API_SYSTEM)
        self.assertIn("code MUST be exactly", gateway.SYSTEM)

    def test_structured_execute_rejects_wrapper_headers_duplicate_fields_and_non_json(self):
        proposals = [
            '{"code":"async () => await produck.call({})"}',
            '{"route_id":"exa:post:/search","headers":{"Authorization":"FAKE"}}',
            '{"route_id":"exa:post:/search","route_id":"firecrawl:post:/scrape"}',
            '{"route_id":"exa:post:/search","body":{"query":"one","query":"two"}}',
            '{"route_id":"exa:post:/search","body":{"numResults":NaN}}',
            '{"route_id":"exa:post:/search","body":"not an object"}',
            '[]', None, '{}); await produck.call({"route_id":"hidden"})',
        ]
        for proposal in proposals:
            with self.subTest(proposal=proposal), self.assertRaises(gateway.RoutePolicyError):
                gateway.parse_api_execute(proposal)

    def test_private_key_files_and_environment_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "dummy-model.key"
            produck_path = Path(directory) / "dummy-router.key"
            model_path.write_text("FAKE_FILE_MODEL_KEY\n")
            produck_path.write_text("FAKE_FILE_ROUTER_KEY\n")
            values = {"MODEL_API_KEY_FILE": str(model_path), "PRODUCK_API_KEY_FILE": str(produck_path),
                      "MODEL_NAME": "synthetic-model", "MODEL_REASONING_EFFORT": "low"}
            with patch.dict(os.environ, values, clear=True):
                config = gateway.configuration()
            self.assertTrue(gateway.ready(config))
            self.assertEqual(config["model_key"], "FAKE_FILE_MODEL_KEY")
            self.assertEqual(config["produck"], "FAKE_FILE_ROUTER_KEY")
            self.assertEqual(config["model_reasoning_effort"], "low")
            self.assertNotIn(directory, json.dumps(config))
            with patch.dict(os.environ, {**values, "MODEL_API_KEY": "FAKE_ENV_MODEL_KEY"}, clear=True):
                self.assertEqual(gateway.configuration()["model_key"], "FAKE_ENV_MODEL_KEY")

    def test_missing_oversized_and_multiline_key_files_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dummy.key"
            with patch.dict(os.environ, {"MODEL_API_KEY_FILE": str(path)}, clear=True):
                self.assertEqual(gateway.configuration()["model_key"], "")
                for content in ("x" * 4097, "x" * 4096 + "\nEXTRA", "FAKE_FIRST\nFAKE_SECOND", "FAKE KEY"):
                    with self.subTest(content_length=len(content)):
                        path.write_text(content)
                        self.assertEqual(gateway.configuration()["model_key"], "")

    def test_http_payload_preserves_function_tools_and_token_cap(self):
        messages = [{"role": "user", "content": "Synthetic question"}]
        response = Response(json.dumps({"choices": [{"message": {"content": "FAKE_MODEL_SECRET FAKE_ROUTER_SECRET"}}]}).encode())
        opener = MagicMock()
        opener.open.return_value = response
        with patch("urllib.request.build_opener", return_value=opener) as build:
            result = gateway.model_request({**CONFIG, "model_reasoning_effort": "low"}, messages, TOOLS)
        opener.open.assert_called_once()
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://model.example/v1/chat/completions")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer FAKE_MODEL_SECRET")
        self.assertEqual(opener.open.call_args.kwargs, {"timeout": 40})
        payload = json.loads(request.data)
        self.assertEqual(payload, {"model": "synthetic-model", "messages": messages,
            "max_completion_tokens": 2400, "tools": TOOLS, "tool_choice": "auto", "reasoning_effort": "low"})
        self.assertEqual(result["choices"][0]["message"]["content"], "[REDACTED] [REDACTED]")
        self.assertTrue(response.closed)
        self.assertEqual(response.read_sizes, [gateway.MAX_MODEL_RESPONSE_BYTES + 1])
        handler = build.call_args.args[0]()
        self.assertIsInstance(handler, HTTPRedirectHandler)
        for code in (301, 302, 303, 307, 308):
            self.assertIsNone(handler.redirect_request(request, None, code, "synthetic", {}, "https://other.example"))

    def test_optional_parameters_are_omitted_by_default(self):
        opener = MagicMock()
        opener.open.return_value = Response(b'{"choices": [{"message": {"content": "synthetic"}}]}')
        with patch("urllib.request.build_opener", return_value=opener):
            gateway.model_request(CONFIG, [], [])
        payload = json.loads(opener.open.call_args.args[0].data)
        self.assertNotIn("reasoning_effort", payload)
        self.assertNotIn("tools", payload)
        self.assertNotIn("tool_choice", payload)
        self.assertNotIn("max_tokens", payload)
        self.assertNotIn("response_format", payload)

    def test_json_mode_is_an_explicit_per_request_setting(self):
        opener = MagicMock()
        opener.open.return_value = Response(b'{"choices": [{"message": {"content": "{}"}}]}')
        with patch("urllib.request.build_opener", return_value=opener):
            gateway.model_request({**CONFIG, "model_json_mode": True}, [], [])
        payload = json.loads(opener.open.call_args.args[0].data)
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertEqual(payload["max_completion_tokens"], 2400)
        self.assertNotIn("tools", payload)
        self.assertNotIn("model_json_mode", CONFIG)

    def test_contract_json_mode_preserves_valid_structure_and_rejects_malformed_structure(self):
        brief = {"question": "Compare sepal length across Iris species.", "mode": "live",
                 "required_columns": [], "time_grain": "unspecified"}
        valid = {"fields": [{"concept": "sepal length", "columns": ["sepal_length"], "kind": "number"},
                            {"concept": "species", "columns": ["species"], "kind": "text"}],
                 "time_grain": "unspecified", "date_columns": [], "geography_columns": [], "notes": []}
        malformed = '{"fields":[{"concept":"sepal length",["sepal_length"],"number"}]}'
        cases = [(json.dumps(valid), True), (malformed, False),
                 (json.dumps({"fields": [{"concept": "sepal length", "kind": "number"}]}), False)]
        for content, expected_valid in cases:
            with self.subTest(valid=expected_valid, content=content):
                run = new_run(brief)
                response = {"choices": [{"message": {"content": content}}],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}}
                model = AsyncMock(return_value=response)
                with patch.object(gateway, "request_model", new=model):
                    asyncio.run(gateway.prepare_contract(run, brief, CONFIG))
                config, messages, tools = model.await_args.args
                self.assertIsNot(config, CONFIG)
                self.assertTrue(config["model_json_mode"])
                self.assertNotIn("model_json_mode", CONFIG)
                self.assertEqual(tools, [])
                self.assertEqual(json.loads(messages[1]["content"]), brief)
                self.assertEqual(run["usage"]["model_calls"], 1)
                if expected_valid:
                    self.assertEqual(run["analysis_contract"]["fields"], valid["fields"])
                    self.assertEqual(run["analysis_contract"]["source"], "model_inferred")
                else:
                    self.assertIsNone(run["analysis_contract"])
                    self.assertEqual(run["events"][-1]["status"], "partial")

    def test_http_failures_have_curated_metadata_and_never_retry_or_read_body(self):
        cases = {429: ("model_rate_limited", True), 401: ("model_auth_failed", False),
                 403: ("model_auth_failed", False), 404: ("model_unavailable", False),
                 410: ("model_unavailable", False), 500: ("model_unavailable", True),
                 503: ("model_unavailable", True), 302: ("model_redirect_blocked", False),
                 400: ("model_request_rejected", False), 422: ("model_request_rejected", False)}
        for status, expected in cases.items():
            with self.subTest(status=status):
                body = MagicMock()
                raw = HTTPError("https://model.example/FAKE_MODEL_SECRET", status,
                                "PRIVATE_PROVIDER_DIAGNOSTIC", {"X-Private": "FAKE_ROUTER_SECRET"}, body)
                opener = MagicMock()
                opener.open.side_effect = raw
                with patch("urllib.request.build_opener", return_value=opener), self.assertRaises(gateway.ModelServiceError) as caught:
                    gateway.model_request(CONFIG, [], [])
                error = caught.exception
                self.assertEqual((error.code, error.retryable), expected)
                self.assertEqual(error.provider_status, status)
                self.assertEqual(str(error), error.public_message)
                self.assertNotIn("FAKE_", str(error))
                self.assertNotIn("PRIVATE_", repr(vars(error)))
                body.read.assert_not_called()
                body.close.assert_called_once()
                opener.open.assert_called_once()

    def test_network_errors_do_not_expose_endpoint_or_diagnostics(self):
        cases = [(TimeoutError("FAKE_MODEL_SECRET"), "model_timeout"),
                 (URLError(socket.timeout("PRIVATE")), "model_timeout"),
                 (URLError("https://model.example/FAKE_MODEL_SECRET"), "model_network_error"),
                 (ConnectionError("PRIVATE"), "model_network_error")]
        for raw, code in cases:
            with self.subTest(code=code, exception=type(raw).__name__):
                opener = MagicMock()
                opener.open.side_effect = raw
                with patch("urllib.request.build_opener", return_value=opener), self.assertRaises(gateway.ModelServiceError) as caught:
                    gateway.model_request(CONFIG, [], [])
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(caught.exception.retryable)
                self.assertNotIn("PRIVATE", str(caught.exception))
                self.assertNotIn("FAKE_", str(caught.exception))
                opener.open.assert_called_once()

    def test_response_size_and_json_object_limits(self):
        cases = [(b"x" * (gateway.MAX_MODEL_RESPONSE_BYTES + 1), "model_response_too_large"),
                 (b"PRIVATE_PROVIDER_DIAGNOSTIC", "model_invalid_response"),
                 (b"\xff", "model_invalid_response"), (b"[]", "model_invalid_response"),
                 (b'{"error":"PRIVATE"}', "model_invalid_response"),
                 (b'{"choices":[]}', "model_invalid_response"),
                 (b'{"choices":[{"message":"PRIVATE"}]}', "model_invalid_response")]
        for body, code in cases:
            with self.subTest(code=code, size=len(body)):
                response = Response(body)
                opener = MagicMock()
                opener.open.return_value = response
                with patch("urllib.request.build_opener", return_value=opener), self.assertRaises(gateway.ModelServiceError) as caught:
                    gateway.model_request(CONFIG, [], [])
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn("PRIVATE", str(caught.exception))
                self.assertTrue(response.closed)
                self.assertEqual(response.read_sizes, [gateway.MAX_MODEL_RESPONSE_BYTES + 1])

    def test_unsafe_api_address_and_invalid_effort_never_send_credentials(self):
        overrides = [{"model_base": base} for base in (
            "http://model.example", "https://fake:secret@model.example", "https://model.example?secret=PRIVATE",
            "https://model.example#secret", "https://[broken", "https://model.example:invalid")]
        overrides += [{"model_reasoning_effort": "PRIVATE"}, {"model_key": ""}]
        for override in overrides:
            with self.subTest(field=next(iter(override))), patch("urllib.request.build_opener") as build, self.assertRaises(gateway.ModelServiceError) as caught:
                gateway.model_request({**CONFIG, **override}, [], [])
            self.assertEqual(caught.exception.code, "model_configuration_error")
            self.assertNotIn("PRIVATE", str(caught.exception))
            build.assert_not_called()


if __name__ == "__main__":
    unittest.main()
