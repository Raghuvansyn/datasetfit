"""In-process HTTP checks; never calls model or Produck providers."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app as service
from engine import new_run
from mcp_gateway import record_usage

BRIEF = {'question': 'Can I analyze Delhi temperatures with population context?',
         'region': 'Delhi', 'start_date': None, 'end_date': None,
         'required_columns': ['date', 'city', 'temperature', 'population'], 'mode': 'demo'}


def completed(client, run_id):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        run = client.get('/api/runs/' + run_id).json()
        if run['status'] in {'completed', 'partial', 'failed'}:
            return run
        time.sleep(0.03)
    raise AssertionError('Fixture run did not complete within five seconds')


class ApiContract(unittest.TestCase):
    def setUp(self):
        service.RUNS.clear()

    def test_invalid_date_types_and_grain_return_validation_errors(self):
        with TestClient(service.app) as client:
            for update in [{'start_date': 2024}, {'end_date': []}, {'time_grain': 'hour'},
                           {'start_date': '2024-02-30'}, {'start_date': '2024-02-02', 'end_date': '2024-02-01'}]:
                with self.subTest(update=update):
                    response = client.post('/api/runs', json={**BRIEF, **update})
                    self.assertEqual(response.status_code, 422)
            self.assertFalse(service.RUNS)

    def test_whitespace_question_cannot_start_a_run(self):
        with TestClient(service.app) as client:
            response = client.post('/api/runs', json={**BRIEF, 'question': ' ' * 20})
            self.assertEqual(response.status_code, 422)
            self.assertFalse(service.RUNS)

    def test_noncanonical_iso_dates_cannot_bypass_or_reverse_date_order(self):
        with TestClient(service.app) as client:
            for start, end in [("20240101", "2024-12-31"), ("2024-12-31", "20240101"),
                               ("2024-W01-1", "2024-12-31")]:
                with self.subTest(start=start, end=end):
                    response = client.post('/api/runs', json={**BRIEF, 'start_date': start, 'end_date': end})
                    self.assertEqual(response.status_code, 422)
            self.assertFalse(service.RUNS)
        request = service.RunRequest(**{**BRIEF, 'start_date': '2024-01-01', 'end_date': '2024-12-31'})
        self.assertEqual((request.start_date, request.end_date), ('2024-01-01', '2024-12-31'))

    def test_missing_keys_health_and_live_rejection(self):
        with patch.dict(os.environ, {}, clear=True), TestClient(service.app) as client:
            health = client.get('/api/health')
            self.assertEqual(health.status_code, 200)
            self.assertFalse(health.json()['ready'])
            payload = {**BRIEF, 'mode': 'live', 'start_date': '', 'end_date': ''}
            response = client.post('/api/runs', json=payload)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(len(service.RUNS), 0)

    def test_partial_provider_usage_never_looks_like_a_complete_total(self):
        run = new_run(BRIEF)
        record_usage(run, {'usage': {'prompt_tokens': 10, 'completion_tokens': 2, 'total_tokens': 12}})
        record_usage(run, {'usage': {'prompt_tokens': 5}})
        record_usage(run, {'usage': {'prompt_tokens': 7, 'completion_tokens': 1, 'total_tokens': 8}})
        self.assertFalse(run['usage']['token_usage_complete'])
        for field in ['input_tokens', 'output_tokens', 'total_tokens']:
            self.assertIsNone(run['usage'][field])
        self.assertEqual(run['usage']['known_input_tokens'], 22)
        self.assertEqual(run['usage']['known_output_tokens'], 3)
        self.assertEqual(run['usage']['known_total_tokens'], 20)

    def test_demo_null_dates_result_report_and_executable_loader(self):
        with patch.dict(os.environ, {}, clear=True), patch('engine.fetch_public') as fetch, TestClient(service.app) as client:
            response = client.post('/api/runs', json=BRIEF)
            self.assertEqual(response.status_code, 202, response.text)
            run = completed(client, response.json()['id'])
            self.assertEqual(run['status'], 'completed')
            self.assertEqual(run['mode'], 'demo')
            self.assertEqual(len(run['candidates']), 3)
            self.assertEqual(run['usage']['mcp_calls'], 0)
            self.assertIsNone(run['usage']['total_tokens'])
            self.assertEqual([c['fit'] for c in run['candidates']], ['partial', 'reject', 'unknown'])
            self.assertTrue(all(any('DEMO FIXTURE' in limit for limit in c['limitations']) for c in run['candidates']))
            report = client.get('/api/runs/' + run['id'] + '/report')
            self.assertEqual(report.status_code, 200)
            self.assertIn('synthetic', report.text.lower())
            loader = client.get('/api/runs/' + run['id'] + '/loader')
            self.assertEqual(loader.status_code, 200)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exec(compile(loader.text, 'downloaded_demo_loader.py', 'exec'), {})
            self.assertEqual(json.loads(stdout.getvalue()), run['candidates'][0]['sample_rows'])
            fetch.assert_not_called()

    def test_live_provider_error_is_redacted(self):
        async def fake_failure(run, request):
            raise RuntimeError('Provider detail includes PRIVATE_FAKE_KEY')
        with patch.dict(os.environ, {}, clear=True), patch('app.ready', return_value=True), patch('app.live_run', side_effect=fake_failure), TestClient(service.app) as client:
            response = client.post('/api/runs', json={**BRIEF, 'start_date': '', 'end_date': '', 'mode': 'live'})
            self.assertEqual(response.status_code, 202)
            run = completed(client, response.json()['id'])
            self.assertEqual(run['status'], 'failed')
            self.assertNotIn('PRIVATE_FAKE_KEY', json.dumps(run))
            self.assertNotIn('PRIVATE_FAKE_KEY', client.get('/api/runs/' + run['id'] + '/report').text)


if __name__ == '__main__':
    unittest.main()
