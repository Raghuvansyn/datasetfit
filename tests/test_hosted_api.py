"""Offline hosted HTTP integration; model/provider work is synthetic or mocked."""
import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app as service
from engine import new_run, validate_candidate
from hosted_runtime import EXPIRED_RUN_ERROR, HostedUnavailableError
from mcp_gateway import ModelServiceError


ORIGIN = "https://datasetfit.example"
BRIEF = {"question": "Inspect the daily rainfall sample for Delhi.", "region": "Delhi",
         "start_date": "2024-01-01", "end_date": "2024-01-31",
         "required_columns": ["date", "city", "rainfall"], "time_grain": "day", "mode": "live"}


async def synthetic_run(run, request):
    run["candidates"] = [validate_candidate(
        {"name": "Offline integration sample", "format": "csv", "url": "https://example.org/test.csv"},
        request, {"body": b"date,city,rainfall\n2024-01-01,Delhi,3\n"})]
    run["status"] = "completed"
    run["summary"] = "Synthetic test inspection completed; no live call was made."


def completed(client, run_id):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        response = client.get("/api/runs/" + run_id)
        if response.status_code != 200:
            raise AssertionError(response.text)
        run = response.json()
        if run["status"] in {"completed", "partial", "failed"}:
            return run
        time.sleep(0.02)
    raise AssertionError("The offline run did not finish.")


class HostedApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "hosted.sqlite3"
        self.env = {"DATASETFIT_HOSTED": "1", "DATASETFIT_STATE_PATH": str(self.path),
            "DATASETFIT_INITIALIZE_STATE": "1", "DATASETFIT_PUBLIC_ORIGIN": ORIGIN,
            "DATASETFIT_LIVE_ENABLED": "1", "MODEL_BACKEND": "api",
            "MODEL_NAME": "offline-test-model", "MODEL_API_KEY": "offline-placeholder",
            "PRODUCK_API_KEY": "offline-placeholder"}
        service.RUNS.clear()

    @contextmanager
    def client(self, **changes):
        with patch.dict(os.environ, {**self.env, **changes}, clear=True), TestClient(
                service.app, base_url=ORIGIN, client=("192.0.2.10", 12345)) as client:
            yield client

    def protected(self, response):
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")

    def test_secure_session_cookie_and_owner_scoped_poll_report_loader(self):
        with patch("app.live_run", side_effect=synthetic_run), self.client() as client:
            response = client.post("/api/runs", json=BRIEF, headers={"Origin": ORIGIN})
            self.assertEqual(response.status_code, 202, response.text)
            cookie = response.headers["set-cookie"]
            for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/", "Max-Age=86400"):
                self.assertIn(attribute, cookie)
            token = client.cookies.get(service.SESSION_COOKIE)
            self.assertNotIn(token, response.text)
            run_id = response.json()["id"]
            run = completed(client, run_id)
            self.assertEqual(run["status"], "completed")
            self.assertEqual(run["request"], {**BRIEF})
            self.assertNotIn(run_id, service.RUNS)
            for suffix in ("", "/report", "/loader"):
                own = client.get("/api/runs/" + run_id + suffix)
                self.assertEqual(own.status_code, 200, own.text)
                self.protected(own)
            client.cookies.clear()
            # An in-memory dictionary entry cannot bypass hosted ownership.
            service.RUNS[run_id] = run
            for suffix in ("", "/report", "/loader"):
                other = client.get("/api/runs/" + run_id + suffix)
                self.assertEqual(other.status_code, 404)
                self.protected(other)
            client.cookies.set(service.SESSION_COOKIE, token)
            self.assertEqual(client.get("/api/runs/" + run_id).status_code, 200)

    def test_post_origin_fetch_metadata_and_json_checks_before_work(self):
        with patch("app.run_demo", side_effect=synthetic_run) as provider, self.client() as client:
            cases = [({"Origin": "https://elsewhere.example"}, 403),
                     ({"Origin": "null"}, 403),
                     ({"Origin": ORIGIN, "Sec-Fetch-Site": "cross-site"}, 403),
                     ({"Origin": "https://forged.example", "Host": "forged.example"}, 403),
                     ({"Content-Type": "text/plain"}, 415)]
            for headers, expected in cases:
                with self.subTest(headers=headers):
                    response = client.post("/api/runs", json={**BRIEF, "mode": "demo"}, headers=headers)
                    self.assertEqual(response.status_code, expected)
                    self.protected(response)
            provider.assert_not_called()
            for headers in ({}, {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}):
                response = client.post("/api/runs", json={**BRIEF, "mode": "demo"}, headers=headers)
                self.assertEqual(response.status_code, 202, response.text)
                completed(client, response.json()["id"])

    def test_render_origin_fallback_and_unconfigured_origin_fail_closed(self):
        with patch("app.run_demo", side_effect=synthetic_run), self.client(
                DATASETFIT_PUBLIC_ORIGIN="", RENDER_EXTERNAL_URL=ORIGIN) as client:
            response = client.post("/api/runs", json={**BRIEF, "mode": "demo"}, headers={"Origin": ORIGIN})
            self.assertEqual(response.status_code, 202)
            completed(client, response.json()["id"])
        with self.client(DATASETFIT_PUBLIC_ORIGIN="", RENDER_EXTERNAL_URL="") as client:
            response = client.post("/api/runs", json={**BRIEF, "mode": "demo"}, headers={"Origin": ORIGIN})
            self.assertEqual(response.status_code, 403)
            self.assertFalse(client.get("/api/health").json()["ready"])
            self.assertEqual(client.post("/api/runs", json=BRIEF).status_code, 503)

    def test_missing_malformed_or_oversized_length_is_rejected_without_body_read(self):
        touched = []

        def untrusted_body():
            touched.append(True)
            raise AssertionError("The rejected request body must not be consumed.")
            yield b"unreachable"

        with patch("app.live_run") as live, self.client() as client:
            for length, expected in ((None, 411), ("invalid", 411), ("-1", 411), ("16385", 413)):
                with self.subTest(length=length):
                    request = client.build_request("POST", "/api/runs", content=untrusted_body(),
                                                   headers={"Content-Type": "application/json"})
                    request.headers.pop("transfer-encoding", None)
                    if length is not None:
                        request.headers["content-length"] = length
                    response = client.send(request)
                    self.assertEqual(response.status_code, expected)
                    self.protected(response)
            self.assertEqual(touched, [])
            live.assert_not_called()

    def test_invalid_public_origin_cannot_enable_a_live_audit(self):
        with patch("app.live_run") as live, self.client(DATASETFIT_PUBLIC_ORIGIN="https://user:password@datasetfit.example/path") as client:
            self.assertFalse(client.get("/api/health").json()["ready"])
            response = client.post("/api/runs", json=BRIEF)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("password", response.text)
            live.assert_not_called()

    def test_captured_allowlist_remains_public_and_other_files_are_private(self):
        with patch("app.live_run") as live, patch("app.run_demo") as demo, self.client() as client:
            for run_id in service.PUBLIC_HOSTED_RUNS:
                for suffix in ("", "/report", "/loader"):
                    response = client.get("/api/runs/" + run_id + suffix)
                    # This captured audit has no suitable inspected sample;
                    # its public loader honestly remains unavailable.
                    expected = 409 if suffix == "/loader" and run_id == "cd11d3da3d4444a2a9478a4ae0505288" else 200
                    self.assertEqual(response.status_code, expected, response.text)
                    self.protected(response)
            for run_id in ("d8ad2813b5634dd6858049832b9a98f4", "f5758fdd3168465990d14087a93ca0fa"):
                self.assertTrue((service.ROOT / "evidence" / ("run-" + run_id + ".json")).exists())
                self.assertEqual(client.get("/api/runs/" + run_id).status_code, 404)
            live.assert_not_called()
            demo.assert_not_called()
            self.assertIsNone(client.cookies.get(service.SESSION_COOKIE))

    def test_hosted_health_reports_limits_toggle_and_storage_boundary(self):
        with self.client(DATASETFIT_LIVE_ENABLED="0") as client:
            response = client.get("/api/health")
            health = response.json()
            self.protected(response)
            self.assertFalse(health["ready"])
            self.assertFalse(health["live_enabled"])
            self.assertTrue(health["hosted"])
            self.assertEqual(health["retention_hours"], 24)
            self.assertEqual(health["state_persistence"], "ephemeral")
            self.assertEqual(health["limits"], {"session_per_day": 3, "ip_per_day": 5,
                                               "global_per_day": 20, "max_active": 1})
            self.assertEqual(client.post("/api/runs", json=BRIEF).status_code, 409)
        with self.client(DATASETFIT_STATE_PERSISTENCE="persistent") as client:
            health = client.get("/api/health").json()
            self.assertTrue(health["ready"])
            self.assertEqual(health["state_persistence"], "persistent")
            self.assertFalse(health["model_auth_verified"])

    def test_hosted_defaults_live_off_and_rejects_local_codex_backend(self):
        env = {key: value for key, value in self.env.items() if key != "DATASETFIT_LIVE_ENABLED"}
        with patch.dict(os.environ, env, clear=True), TestClient(service.app, base_url=ORIGIN) as client:
            self.assertFalse(client.get("/api/health").json()["ready"])
            self.assertEqual(client.post("/api/runs", json=BRIEF).status_code, 409)
        with patch("app.ready", return_value=True), patch("app.live_run") as live, self.client(MODEL_BACKEND="codex") as client:
            self.assertFalse(client.get("/api/health").json()["ready"])
            self.assertEqual(client.post("/api/runs", json=BRIEF).status_code, 409)
            live.assert_not_called()
        with patch.dict(os.environ, {}, clear=True), patch("app.ready", return_value=True), TestClient(service.app) as client:
            health = client.get("/api/health").json()
            self.assertFalse(health["hosted"])
            self.assertTrue(health["ready"])

    def test_single_active_run_and_retry_after_are_enforced(self):
        async def wait_forever(run, request):
            await asyncio.Event().wait()

        with patch("app.live_run", side_effect=wait_forever), self.client() as client:
            first = client.post("/api/runs", json=BRIEF)
            self.assertEqual(first.status_code, 202)
            rejected = client.post("/api/runs", json=BRIEF)
            self.assertEqual(rejected.status_code, 429)
            self.assertEqual(rejected.json()["code"], "concurrency_limit")
            self.assertGreater(int(rejected.headers["retry-after"]), 0)
            self.protected(rejected)

    def test_session_daily_quota_applies_after_completed_runs(self):
        with patch("app.live_run", side_effect=synthetic_run) as live, self.client() as client:
            for _ in range(3):
                response = client.post("/api/runs", json=BRIEF)
                self.assertEqual(response.status_code, 202)
                completed(client, response.json()["id"])
            response = client.post("/api/runs", json=BRIEF)
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.json()["code"], "session_daily_limit")
            self.assertEqual(live.call_count, 3)

    def test_missing_or_deleted_store_denies_fresh_and_private_access(self):
        with self.client(DATASETFIT_INITIALIZE_STATE="0") as client:
            self.assertFalse(self.path.exists())
            self.assertFalse(client.get("/api/health").json()["state_available"])
            self.assertEqual(client.post("/api/runs", json={**BRIEF, "mode": "demo"}).status_code, 503)
            self.assertEqual(client.get("/api/runs/293199812b1c45b282d2a6c13091437e").status_code, 200)
        with patch("app.live_run", side_effect=synthetic_run) as live, self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            run_id = response.json()["id"]
            run = completed(client, run_id)
            service.RUNS[run_id] = run
            self.path.unlink()
            for suffix in ("", "/report", "/loader"):
                self.assertEqual(client.get("/api/runs/" + run_id + suffix).status_code, 503)
            failure = client.post("/api/runs", json=BRIEF)
            self.assertEqual(failure.status_code, 503)
            self.assertNotIn(str(self.path), failure.text)
            self.protected(failure)
            self.assertFalse(self.path.exists())
            self.assertEqual(live.call_count, 1)
            self.assertEqual(client.get("/api/runs/293199812b1c45b282d2a6c13091437e").status_code, 200)

    def test_only_explicit_render_cloudflare_header_can_supply_client_ip(self):
        cases = [({}, "192.0.2.10"),
                 ({"DATASETFIT_CLIENT_IP_SOURCE": "render-cloudflare", "RENDER": "false"}, "192.0.2.10"),
                 ({"DATASETFIT_CLIENT_IP_SOURCE": "render-cloudflare", "RENDER": "true"}, "198.51.100.8")]
        with patch("app.run_demo", side_effect=synthetic_run):
            for changes, expected in cases:
                with self.subTest(changes=changes), self.client(**changes) as client:
                    runtime = service.app.state.hosted_runtime
                    with patch.object(runtime, "reserve_run", wraps=runtime.reserve_run) as reserve:
                        response = client.post("/api/runs", json={**BRIEF, "mode": "demo"},
                            headers={"CF-Connecting-IP": "198.51.100.8", "X-Forwarded-For": "203.0.113.9"})
                        self.assertEqual(response.status_code, 202, response.text)
                        self.assertEqual(reserve.call_args.args[1], expected)
                        completed(client, response.json()["id"])

    def test_invalid_trusted_client_header_starts_no_work(self):
        with patch("app.live_run") as live, self.client(
                DATASETFIT_CLIENT_IP_SOURCE="render-cloudflare", RENDER="true") as client:
            for headers in ({}, {"CF-Connecting-IP": "198.51.100.1, 203.0.113.1"}, {"CF-Connecting-IP": "unknown"}):
                response = client.post("/api/runs", json=BRIEF, headers=headers)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["code"], "client_identity_unavailable")
            live.assert_not_called()

    def test_progress_is_persisted_before_terminal_completion(self):
        entered = threading.Event()

        async def staged(run, request):
            run["summary"] = "Synthetic progress observation."
            entered.set()
            await asyncio.sleep(0.3)
            await synthetic_run(run, request)

        with patch("app.PROGRESS_SECONDS", 0.02), patch("app.live_run", side_effect=staged), self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            self.assertTrue(entered.wait(1))
            deadline = time.monotonic() + 1
            observed = None
            while time.monotonic() < deadline:
                observed = client.get("/api/runs/" + response.json()["id"]).json()
                if observed["summary"]:
                    break
                time.sleep(0.01)
            self.assertEqual(observed["status"], "running")
            self.assertEqual(observed["summary"], "Synthetic progress observation.")
            self.assertEqual(completed(client, response.json()["id"])["status"], "completed")

    def test_provider_errors_are_redacted_and_safe_model_codes_survive(self):
        async def failure(run, request):
            raise RuntimeError("Authorization: Bearer PRIVATE_HOSTED_TEST_SENTINEL")

        with patch("app.live_run", side_effect=failure), self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            run = completed(client, response.json()["id"])
            self.assertEqual(run["status"], "failed")
            self.assertNotIn("PRIVATE_HOSTED_TEST_SENTINEL", json.dumps(run))
            self.assertNotIn("PRIVATE_HOSTED_TEST_SENTINEL", client.get("/api/runs/" + run["id"] + "/report").text)
        safe = "The model service reached its rate or quota limit. Please try again later."

        async def rate_limited(run, request):
            raise ModelServiceError("model_rate_limited", safe, retryable=True, provider_status=429) from RuntimeError("PRIVATE_DIRECT_CAUSE_SENTINEL")

        with patch("app.live_run", side_effect=rate_limited), self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            run = completed(client, response.json()["id"])
            self.assertEqual(run["error"], safe)
            self.assertEqual(run["error_code"], "model_rate_limited")
            self.assertEqual(run["provider_status"], 429)
            self.assertIs(run["retryable"], True)
            report = client.get("/api/runs/" + run["id"] + "/report")
            self.assertIn(safe, report.text)
            self.assertNotIn("PRIVATE_", json.dumps(run) + report.text)

    def test_failed_final_save_preserves_curated_provider_error(self):
        safe = "The model service could not be reached."

        async def failure(run, request):
            raise ModelServiceError("model_network_error", safe, retryable=True)

        runtime = Mock()
        runtime.save_run.side_effect = [True, HostedUnavailableError("storage_unavailable", "Storage is unavailable.")]
        run = new_run(BRIEF)
        with patch("app.live_run", side_effect=failure):
            asyncio.run(service.execute_run(run, BRIEF, runtime))
        self.assertEqual(run["error"], safe)
        self.assertEqual(run["error_code"], "model_network_error")
        self.assertEqual(run["status"], "failed")

    def test_nested_model_failures_preserve_safe_quota_and_auth_messages_in_report(self):
        cases = [("model_rate_limited", "The model service reached its rate or quota limit. Please try again later.", 429, True),
                 ("model_auth_failed", "The model service could not authenticate this server. The operator needs to check its configuration.", 401, False)]
        with self.client() as client:
            for code, message, status, retryable in cases:
                with self.subTest(code=code):
                    leaf = ModelServiceError(code, message, provider_status=status, retryable=retryable)
                    leaf.__cause__ = RuntimeError("PRIVATE_GROUP_CAUSE_SENTINEL")
                    failure = ExceptionGroup("PRIVATE_OUTER_GROUP_SENTINEL", [
                        ExceptionGroup("PRIVATE_INNER_GROUP_SENTINEL", [leaf])])

                    async def grouped_failure(run, request):
                        raise failure

                    with patch("app.live_run", side_effect=grouped_failure):
                        response = client.post("/api/runs", json=BRIEF)
                        self.assertEqual(response.status_code, 202)
                        run = completed(client, response.json()["id"])
                        self.assertEqual(run["error"], message)
                        self.assertEqual(run["error_code"], code)
                        self.assertEqual(run["provider_status"], status)
                        self.assertIs(run["retryable"], retryable)
                        self.assertEqual(run["status"], "failed")
                        report = client.get("/api/runs/" + run["id"] + "/report")
                        self.assertEqual(report.status_code, 200)
                        self.assertIn(message, report.text)
                        self.assertNotIn("PRIVATE_", json.dumps(run) + report.text)

    def test_model_unavailable_retains_http_status_without_exporting_raw_details(self):
        message = "The configured model is currently unavailable."
        with self.client() as client:
            for grouped, status, retryable in ((False, 503, True), (True, 404, False)):
                with self.subTest(grouped=grouped):
                    leaf = ModelServiceError("model_unavailable", message, provider_status=status, retryable=retryable)
                    leaf.provider_body = "PRIVATE_BODY_SENTINEL"
                    leaf.provider_url = "https://example.org/PRIVATE_URL_SENTINEL"
                    failure = ExceptionGroup("PRIVATE_GROUP_SENTINEL", [leaf]) if grouped else leaf

                    async def model_failure(run, request):
                        raise failure

                    with patch("app.live_run", side_effect=model_failure):
                        response = client.post("/api/runs", json=BRIEF)
                        run = completed(client, response.json()["id"])
                        self.assertEqual(run["provider_status"], status)
                        self.assertIs(run["retryable"], retryable)
                        report = client.get("/api/runs/" + run["id"] + "/report")
                        self.assertIn(message, report.text)
                        self.assertNotIn("PRIVATE_", json.dumps(run) + report.text)

    def test_invalid_model_diagnostic_types_are_not_serialized(self):
        message = "The configured model is currently unavailable."
        for status in (None, True, 99, 600, 503.0, "PRIVATE_STATUS_SENTINEL"):
            for grouped in (False, True):
                with self.subTest(status=status, grouped=grouped):
                    leaf = ModelServiceError("model_unavailable", message, provider_status=status,
                                             retryable="PRIVATE_RETRY_SENTINEL")
                    failure = ExceptionGroup("PRIVATE_GROUP_SENTINEL", [leaf]) if grouped else leaf

                    async def model_failure(run, request):
                        raise failure

                    run = new_run(BRIEF)
                    with patch("app.live_run", side_effect=model_failure):
                        asyncio.run(service.execute_run(run, BRIEF))
                    self.assertIsNone(run["provider_status"])
                    self.assertIs(run["retryable"], False)
                    self.assertNotIn("PRIVATE_", json.dumps(run))

    def test_nested_single_curated_value_error_keeps_its_public_message(self):
        message = "Research did not finish within the bounded model-step budget."

        async def grouped_failure(run, request):
            raise ExceptionGroup("PRIVATE_GROUP_SENTINEL", [ExceptionGroup("Nested", [ValueError(message)])])

        with patch("app.live_run", side_effect=grouped_failure), self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            run = completed(client, response.json()["id"])
            self.assertEqual(run["error"], message)
            self.assertNotIn("PRIVATE_", json.dumps(run))

    def test_mixed_or_unknown_exception_groups_remain_generic(self):
        safe = ModelServiceError("model_rate_limited", "The model service reached its rate or quota limit. Please try again later.")
        groups = [ExceptionGroup("PRIVATE_GROUP", [safe, RuntimeError("PRIVATE_LEAF")]),
                  ExceptionGroup("PRIVATE_GROUP", [ValueError("PRIVATE_LEAF")]),
                  ExceptionGroup("PRIVATE_GROUP", [RuntimeError("PRIVATE_LEAF")]),
                  ExceptionGroup("PRIVATE_GROUP", [safe, safe])]
        for failure in groups:
            with self.subTest(leaves=len(failure.exceptions)):
                async def grouped_failure(run, request):
                    raise failure

                run = new_run(BRIEF)
                with patch("app.live_run", side_effect=grouped_failure):
                    asyncio.run(service.execute_run(run, BRIEF))
                self.assertEqual(run["error"], service._GENERIC_SERVICE_ERROR)
                self.assertNotIn("error_code", run)
                self.assertNotIn("PRIVATE_", json.dumps(run))

    def test_exception_group_traversal_has_depth_and_node_limits(self):
        safe = ModelServiceError("model_rate_limited", "The model service reached its rate or quota limit. Please try again later.")
        deep = safe
        for _ in range(10):
            deep = ExceptionGroup("PRIVATE_GROUP", [deep])
        broad = ExceptionGroup("PRIVATE_GROUP", [safe] * 33)
        for failure in (deep, broad):
            async def grouped_failure(run, request):
                raise failure

            run = new_run(BRIEF)
            with patch("app.live_run", side_effect=grouped_failure):
                asyncio.run(service.execute_run(run, BRIEF))
            self.assertEqual(run["error"], service._GENERIC_SERVICE_ERROR)
            self.assertNotIn("error_code", run)
            self.assertNotIn("PRIVATE_", json.dumps(run))

    def test_expired_run_cannot_be_replaced_by_late_worker_completion(self):
        async def staged(run, request):
            await asyncio.sleep(0.3)
            await synthetic_run(run, request)

        with patch("app.PROGRESS_SECONDS", 0.02), patch("app.live_run", side_effect=staged), self.client() as client:
            response = client.post("/api/runs", json=BRIEF)
            run_id = response.json()["id"]
            runtime = service.app.state.hosted_runtime
            future = int(time.time()) + 301
            with patch.object(runtime, "_clock", return_value=future):
                expired = client.get("/api/runs/" + run_id).json()
                self.assertEqual(expired["status"], "failed")
                self.assertEqual(expired["error"], EXPIRED_RUN_ERROR)
                time.sleep(0.08)
                later = client.get("/api/runs/" + run_id).json()
                self.assertEqual(later["error"], EXPIRED_RUN_ERROR)
                self.assertEqual(later["candidates"], [])


if __name__ == "__main__":
    unittest.main()
