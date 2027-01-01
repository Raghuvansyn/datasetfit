"""Catalog proposal boundaries; no provider requests or JavaScript execution."""
import json
import unittest

from search_policy import SearchPolicyError, api_search_tool, parse_api_search


class SearchPolicyTests(unittest.TestCase):
    def test_query_text_is_json_data_not_an_executable_program(self):
        query = 'fetch and process public data; import constructor "); process.exit(); // \\ \n\t\u2028'
        code = parse_api_search(json.dumps({"query": query, "provider": "exa", "limit": 5}))
        prefix = "async () => await produck.search("
        self.assertTrue(code.startswith(prefix))
        self.assertTrue(code.endswith(")"))
        args = code[len(prefix):-1]
        decoded, end = json.JSONDecoder().raw_decode(args)
        self.assertEqual(decoded, query)
        self.assertEqual(json.loads(args[end + 2:]), {"limit": 5, "provider": "exa"})
        self.assertEqual(args[end:end + 2], ", ")
        self.assertNotIn("\n", code)
        self.assertNotIn("\u2028", code)

    def test_default_limit_and_route_metadata_are_bounded(self):
        code = parse_api_search('{"query":"search public datasets"}')
        self.assertEqual(code, 'async () => await produck.search("search public datasets", {"limit": 3})')
        self.assertEqual(parse_api_search('{"route_id":"exa:post:/search"}'),
                         'async () => await produck.getRoute("exa:post:/search")')
        self.assertEqual(parse_api_search('{"route_id":"example:get:/"}'),
                         'async () => await produck.getRoute("example:get:/")')

    def test_no_model_javascript_or_credential_fields_are_accepted(self):
        for proposal in [
            {"code": "async () => await fetch('https://example.org')"},
            {"query": "public data", "code": "async () => 1"},
            {"query": "public data", "headers": {"Authorization": "FAKE_SENTINEL"}},
            {"query": "public data", "route_id": "exa:post:/search"},
            {"route_id": "exa:post:/search", "provider": "exa"},
            {"route_id": "exa:post:/search", "limit": 1},
        ]:
            with self.subTest(proposal=proposal), self.assertRaises(SearchPolicyError) as error:
                parse_api_search(json.dumps(proposal))
            self.assertNotIn("FAKE_SENTINEL", str(error.exception))

    def test_strict_json_rejects_ambiguous_or_non_object_proposals(self):
        for arguments in [None, {}, "", "{", "[]", "null", '"query"',
                          '{"query":"one","query":"two"}',
                          '{"query":"public","limit":NaN}',
                          '{"query":"public","limit":Infinity}',
                          '{"route_id":"exa:post:/search","route_id":"other:get:/"}']:
            with self.subTest(arguments=arguments), self.assertRaises(SearchPolicyError):
                parse_api_search(arguments)

    def test_limit_is_a_small_integer_not_a_boolean_or_float(self):
        for limit in [True, False, 1.0, 0, 6, -1, "3", None, [], {}]:
            with self.subTest(limit=limit), self.assertRaises(SearchPolicyError):
                parse_api_search(json.dumps({"query": "data", "limit": limit}))

    def test_provider_and_route_ids_cannot_change_the_operation(self):
        for provider in ["", " ", "Exa", "exa;fetch", "x" * 81, None, 3]:
            with self.subTest(provider=provider), self.assertRaises(SearchPolicyError):
                parse_api_search(json.dumps({"query": "data", "provider": provider}))
        for route in ["", "exa:delete:/search", "https://example.org", "exa:get:/a b", "exa:get:/a\n", None]:
            with self.subTest(route=route), self.assertRaises(SearchPolicyError):
                parse_api_search(json.dumps({"route_id": route}))

    def test_size_and_control_character_limits(self):
        for query in ["", " ", "x" * 1001, "x\x00y", "x\x7fy", 1, [], None]:
            with self.subTest(query=query), self.assertRaises(SearchPolicyError):
                parse_api_search(json.dumps({"query": query}))
        with self.assertRaises(SearchPolicyError):
            parse_api_search(" " * 4097)
        with self.assertRaises(SearchPolicyError):
            parse_api_search(json.dumps({"query": "😀" * 1000}, ensure_ascii=False))

    def test_adapter_preserves_tool_identity_and_reference_without_mutation(self):
        original = {"type": "function", "function": {"name": "search", "description": "ACTUAL_ROUTER_REFERENCE",
                    "parameters": {"type": "object", "properties": {"code": {"type": "string"}}}}}
        copied = json.loads(json.dumps(original))
        adapted = api_search_tool(original)
        self.assertEqual(original, copied)
        self.assertEqual(adapted["function"]["name"], "search")
        self.assertIn("ACTUAL_ROUTER_REFERENCE", adapted["function"]["description"])
        self.assertEqual(set(adapted["function"]["parameters"]["properties"]), {"query", "provider", "limit", "route_id"})
        self.assertFalse(adapted["function"]["parameters"]["additionalProperties"])


if __name__ == "__main__":
    unittest.main()
