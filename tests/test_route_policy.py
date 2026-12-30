"""Controlled route policy regression tests; no network or provider calls."""
import asyncio
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from route_policy import RoutePolicyError, canonical_call, parse_call, route_from_lookup
from safe_fetch import FetchError


def proposal(value):
    return "async () => await produck.call(" + json.dumps(value) + ")"


def metadata(route="github:get:/search/repositories", *, method="GET", auth="public"):
    return {"routeId": route, "method": method, "auth_policy": auth, "auth_status": auth}


class RoutePolicyTests(unittest.TestCase):
    def test_canonical_json_only_call_preserves_data_without_executing_code(self):
        call = {"route_id": "github:get:/search/repositories", "query": {"q": "gapminder"}}
        self.assertEqual(parse_call(proposal(call)), call)
        canonical = canonical_call(call, metadata())
        self.assertEqual(parse_call(canonical), call)

    def test_extra_javascript_single_quotes_headers_and_duplicate_keys_rejected(self):
        invalid = ["async () => { return produck.call({}); }",
                   "async () => await produck.call({'route_id':'github:get:/search/repositories'})",
                   proposal({"route_id": "github:get:/search/repositories", "headers": {}}),
                   'async () => await produck.call({"route_id":"github:get:/search/repositories","route_id":"other:get:/x"})',
                   proposal({"route_id": "github:delete:/repo"}),
                   proposal({"route_id": "github:get:/search/repositories", "query": []})]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(RoutePolicyError):
                parse_call(value)

    def test_metadata_must_be_from_exact_successful_lookup(self):
        route = metadata()
        envelope = {"isError": False, "structuredContent": {"error": None, "result": route}}
        self.assertEqual(route_from_lookup(envelope, route["routeId"]), route)
        for invalid in [{**envelope, "isError": True},
                        {"isError": False, "structuredContent": {"result": {"fake": route}}}]:
            with self.assertRaises(RoutePolicyError):
                route_from_lookup(invalid, route["routeId"])

    def test_managed_get_and_unvetted_post_are_rejected(self):
        for route in [metadata(auth="managed"), metadata("github:post:/repos", method="POST")]:
            with self.assertRaises(RoutePolicyError):
                canonical_call({"route_id": route["routeId"]}, route)

    def test_exa_is_bounded_and_browser_actions_cannot_enter_body(self):
        route = metadata("exa:post:/search", method="POST", auth="instant")
        safe = {"route_id": route["routeId"], "body": {"query": "public gapminder CSV"}}
        self.assertNotIn("numResults", parse_call(canonical_call(safe, route))["body"])
        for body in [{"query": "data", "numResults": 100}, {"query": "data", "type": "deep"},
                     {"query": "data", "contents": {"actions": ["click"]}}]:
            with self.assertRaises(RoutePolicyError):
                canonical_call({**safe, "body": body}, route)

    def test_scrape_requires_a_validated_public_target(self):
        route = metadata("firecrawl:post:/scrape", method="POST", auth="instant")
        call = {"route_id": route["routeId"], "body": {"url": "https://example.org/data"}}
        with patch("route_policy.public_target", return_value=(None, None)) as target:
            self.assertEqual(parse_call(canonical_call(call, route))["body"]["formats"], ["markdown"])
            target.assert_called()
        with patch("route_policy.public_target", side_effect=FetchError("private")), self.assertRaises(RoutePolicyError):
            canonical_call(call, route)
        with self.assertRaises(RoutePolicyError):
            canonical_call({**call, "body": {**call["body"], "actions": []}}, route)


if __name__ == "__main__":
    unittest.main()
