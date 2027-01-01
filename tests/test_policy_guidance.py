"""Offline planner guidance and authoritative route-policy recovery checks."""
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mcp_gateway as gateway
from route_policy import RoutePolicyError, parse_call
import test_live_recovery as recovery
from test_live_recovery import (CONTRACT, EXA, FINAL, discovery, execute,
                                metadata, model_message, receipt)


TAVILY = "tavily:post:/search"


class PolicyGuidanceTests(unittest.TestCase):
    def exercise(self, *args, **kwargs):
        return recovery.OfflineLiveRecoveryTests().exercise(*args, **kwargs)

    def test_model_schema_exposes_only_vetted_posts_or_existing_get_syntax(self):
        original = {"function": {"description": "ORIGINAL_ROUTER_REFERENCE"}}
        function = gateway.api_execute_tool(original)["function"]
        properties = function["parameters"]["properties"]
        pattern = properties["route_id"]["pattern"]
        for route in (EXA, "firecrawl:post:/scrape", "github:get:/repos/{owner}/{repo}", "data_api:get:/"):
            with self.subTest(route=route):
                self.assertIsNotNone(re.fullmatch(pattern, route))
        for route in (TAVILY, "github:post:/issues", "exa:post:/other", "firecrawl:post:/crawl",
                      "github:delete:/issues/1", "exa:get:/with space", "EXA:post:/search", "x:get:/" + "x" * 201):
            with self.subTest(route=route):
                self.assertIsNone(re.fullmatch(pattern, route))
        body = properties["body"]
        self.assertFalse(body["additionalProperties"])
        self.assertEqual({key: value["type"] for key, value in body["properties"].items()},
                         {"query": "string", "url": "string"})
        self.assertIn("all other POST routes are forbidden", function["description"])
        self.assertIn("ORIGINAL_ROUTER_REFERENCE", function["description"])

    def test_unsupported_instant_post_stays_blocked_then_scoped_discovery_can_recover(self):
        rejected = model_message(tool="execute", arguments={"route_id": TAVILY,
                                "body": {"query": "PRIVATE_QUERY_SENTINEL"}})
        responses = [model_message(CONTRACT),
                     model_message(tool="search", arguments={"query": "web search"}), rejected,
                     model_message(tool="search", arguments={"query": "search public web pages", "provider": "exa"}),
                     execute(EXA), model_message(FINAL)]
        run, client, fetch, captured = self.exercise(responses,
            [metadata(TAVILY), metadata(TAVILY), metadata(EXA), metadata(EXA), receipt(EXA, 200)])
        calls = client.call_tool.await_args_list
        actual = [parse_call(call.args[1]["code"]) for call in calls if call.args[0] == "execute"]
        self.assertEqual([call["route_id"] for call in actual], [EXA])
        self.assertIn('produck.search("search public web pages", {"limit": 3, "provider": "exa"})', calls[2].args[1]["code"])
        self.assertIn('produck.getRoute("exa:post:/search")', calls[3].args[1]["code"])
        self.assertEqual(run["status"], "completed")
        self.assertEqual((run["usage"]["model_calls"], run["usage"]["mcp_calls"]), (6, 5))
        self.assertLessEqual(run["usage"]["model_calls"], 8)
        self.assertLessEqual(run["usage"]["mcp_calls"], 12)
        feedback = [item["content"] for item in captured[3]["messages"] if item["role"] == "tool"][-1]
        self.assertIn("Only discovered public GET routes or vetted public-data search/scrape routes are allowed.", feedback)
        self.assertIn("Do not repeat the identical rejected proposal", feedback)
        self.assertIn("Do not retry this disallowed route", feedback)
        self.assertIn("provider 'exa'", feedback)
        self.assertIn("firecrawl:post:/scrape", feedback)
        errors = [item for item in run["events"] if item["tool"] == "execute/route_not_permitted"]
        self.assertEqual(len(errors), 1)
        self.assertNotIn("PRIVATE_QUERY_SENTINEL", json.dumps(run["events"]))
        self.assertNotIn(TAVILY, json.dumps(run["events"]))
        fetch.assert_called_once()

    def test_repeated_disallowed_route_never_executes_or_spends_another_metadata_lookup(self):
        denied = model_message(tool="execute", arguments={"route_id": TAVILY, "body": {"query": "public data"}})
        responses = [model_message(CONTRACT), discovery(), denied, denied, model_message(FINAL)]
        run, client, fetch, _ = self.exercise(responses, [metadata(EXA), metadata(TAVILY)], expect_failure=True)
        self.assertEqual(client.call_tool.await_count, 2)
        self.assertTrue(all(call.args[0] == "search" for call in client.call_tool.await_args_list))
        self.assertEqual(run["usage"]["mcp_calls"], 2)
        self.assertEqual(len([item for item in run["events"] if item["tool"] == "execute/route_not_permitted"]), 2)
        self.assertEqual(run["service_receipts"], [])
        fetch.assert_not_called()

    def test_valid_route_parameter_correction_is_not_blacklisted(self):
        bad = model_message(tool="execute", arguments={"route_id": EXA, "body": {"query": "public data", "numResults": 10}})
        # The model surface is deliberately minimal; backend policy continues
        # to accept its existing bounded options rather than silently stripping.
        corrected = model_message(tool="execute", arguments={"route_id": EXA, "body": {"query": "public data", "numResults": 2}})
        responses = [model_message(CONTRACT), discovery(), bad, corrected, model_message(FINAL)]
        run, client, _, captured = self.exercise(responses, [metadata(EXA), metadata(EXA), receipt(EXA, 200)])
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["usage"]["mcp_calls"], 3)
        dispatched = [parse_call(call.args[1]["code"]) for call in client.call_tool.await_args_list if call.args[0] == "execute"]
        self.assertEqual(len(dispatched), 1)
        self.assertEqual(dispatched[0]["body"]["numResults"], 2)
        feedback = [item["content"] for item in captured[3]["messages"] if item["role"] == "tool"][-1]
        self.assertIn("Search is limited to five results.", feedback)
        self.assertIn("after correcting the rejected parameters", feedback)
        self.assertNotIn("Do not retry this disallowed route", feedback)

    def test_unknown_policy_error_cannot_expose_raw_text_in_feedback_or_events(self):
        secret = "PRIVATE_PROVIDER_ERROR_WITH_URL_AND_KEY"
        responses = [model_message(CONTRACT), discovery(), execute(EXA), model_message(FINAL)]
        with patch.object(gateway, "canonical_call", side_effect=RoutePolicyError(secret)):
            run, client, fetch, captured = self.exercise(responses, [metadata(EXA), metadata(EXA)], expect_failure=True)
        self.assertNotIn(secret, json.dumps(run["events"]))
        self.assertNotIn(secret, json.dumps(captured[-1]["messages"]))
        self.assertTrue(any(item["tool"] == "execute/route_policy" for item in run["events"]))
        self.assertTrue(all(call.args[0] == "search" for call in client.call_tool.await_args_list))
        fetch.assert_not_called()

    def test_scoped_guidance_is_visible_before_discovery_and_primary_page_verification(self):
        self.assertIn("provider 'exa'", gateway.API_SYSTEM)
        self.assertIn("provider 'firecrawl'", gateway.API_SYSTEM)
        self.assertIn("provider 'exa'", gateway.planning_guidance(0, 0, set()))
        self.assertIn("provider 'firecrawl'", gateway.planning_guidance(2, 3, {"exa"}))
        run, _, _, captured = self.exercise([model_message(CONTRACT), discovery(), execute(EXA), model_message(FINAL)],
                                           [metadata(EXA), metadata(EXA), receipt(EXA, 200)])
        definitions = {item["function"]["name"]: item["function"] for item in captured[1]["tools"]}
        self.assertIn("provider 'exa'", definitions["search"]["description"])
        self.assertIn("do not bypass discovery", definitions["search"]["description"])
        self.assertEqual(run["usage"]["mcp_calls"], 3)


if __name__ == "__main__":
    unittest.main()
