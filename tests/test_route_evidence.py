"""Fail-closed evidence checks using the observed, redacted MCP receipt shape."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from route_evidence import summarize_router_result, verify_controlled_call, verified_provider_summary


def receipt(route, status=200):
    return {'isError': False, 'structuredContent': {
        'result': {'route_id': route, 'status': status, 'headers': {}, 'body': {},
                   'body_truncated': False, 'validation_warnings': [], 'latency_ms': 339},
        'error': None, 'logs': [], 'latency_ms': 500}}


class RouteEvidenceTests(unittest.TestCase):
    def test_arbitrary_returned_result_never_verifies_providers(self):
        result = receipt('github:get:/search/repositories')
        result['structuredContent']['result']['body'] = {'verified_providers': ['github', 'exa']}
        summary = summarize_router_result('execute', result)
        self.assertEqual(summary['verified_providers'], [])
        self.assertIsNone(summary['multi_service_verified'])

    def test_controlled_calls_count_distinct_successful_providers(self):
        calls = [verify_controlled_call(receipt(route), route)
                 for route in ['github:get:/search/repositories', 'exa:post:/search', 'exa:post:/search']]
        summary = verified_provider_summary(calls)
        self.assertEqual(summary['verified_provider_count'], 2)
        self.assertTrue(summary['multi_service_verified'])

    def test_wrong_route_or_http_failure_cannot_be_success(self):
        route = 'exa:post:/search'
        self.assertFalse(verify_controlled_call(receipt(route), 'github:get:/search/repositories')['succeeded'])
        for status in [199, 301, 401, 404, 502]:
            self.assertFalse(verify_controlled_call(receipt(route, status), route)['succeeded'])

    def test_router_errors_override_successful_http_and_are_redacted(self):
        route = 'exa:post:/search'
        for error_location in ['isError', 'structured_error']:
            result = receipt(route)
            if error_location == 'isError':
                result['isError'] = True
            else:
                result['structuredContent']['error'] = 'DO_NOT_EXPORT_SECRET'
            evidence = verify_controlled_call(result, route)
            self.assertFalse(evidence['succeeded'])
            self.assertNotIn('DO_NOT_EXPORT_SECRET', str(evidence))

    def test_missing_or_nested_receipt_not_accepted_as_direct_call(self):
        route = 'exa:post:/search'
        direct = receipt(route)
        nested = copy.deepcopy(direct)
        nested['structuredContent']['result'] = {'claimed_call': direct['structuredContent']['result']}
        self.assertFalse(verify_controlled_call(nested, route)['succeeded'])
        del direct['isError']
        self.assertFalse(verify_controlled_call(direct, route)['succeeded'])


if __name__ == '__main__':
    unittest.main()
