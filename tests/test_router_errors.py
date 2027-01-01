"""Router startup failures retain safe metadata at the application boundary."""
import asyncio
import json
import unittest
from unittest.mock import patch

import app
from engine import new_run, report_markdown
from router_connection import RouterSetupError


class RouterErrorBoundaryTests(unittest.TestCase):
    def test_direct_and_single_group_setup_errors_keep_safe_fields(self):
        brief = {"question": "Synthetic public dataset question", "mode": "live"}
        for grouped in (False, True):
            with self.subTest(grouped=grouped):
                leaf = RouterSetupError("router_unavailable", retryable=True, provider_status=503)
                leaf.private_response = "PRIVATE_ROUTER_SENTINEL"
                leaf.__cause__ = RuntimeError("PRIVATE_CAUSE_SENTINEL")
                failure = ExceptionGroup("PRIVATE_GROUP_SENTINEL", [leaf]) if grouped else leaf

                async def failed_provider(run, request):
                    raise failure

                run = new_run(brief)
                with patch("app.live_run", side_effect=failed_provider):
                    asyncio.run(app.execute_run(run, brief))
                self.assertEqual(run["status"], "failed")
                self.assertEqual(run["error_code"], "router_unavailable")
                self.assertEqual(run["provider_status"], 503)
                self.assertIs(run["retryable"], True)
                self.assertEqual(run["error"], leaf.public_message)
                self.assertNotIn("PRIVATE_", json.dumps(run) + report_markdown(run))
                self.assertEqual(run["usage"]["mcp_calls"], 0)

    def test_mixed_setup_failure_group_does_not_promote_one_leaf_to_whole_cause(self):
        brief = {"question": "Synthetic public dataset question", "mode": "live"}
        failure = ExceptionGroup("PRIVATE_GROUP_SENTINEL", [
            RouterSetupError("router_unavailable", retryable=True, provider_status=503),
            RuntimeError("PRIVATE_UNRELATED_SENTINEL")])

        async def failed_provider(run, request):
            raise failure

        run = new_run(brief)
        with patch("app.live_run", side_effect=failed_provider):
            asyncio.run(app.execute_run(run, brief))
        self.assertEqual(run["error"], app._GENERIC_SERVICE_ERROR)
        self.assertNotIn("error_code", run)
        self.assertNotIn("PRIVATE_", json.dumps(run) + report_markdown(run))


if __name__ == "__main__":
    unittest.main()
