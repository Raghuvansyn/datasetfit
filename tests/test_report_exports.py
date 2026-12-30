"""Reports preserve useful recorded evidence without exporting raw failures."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app as service
from engine import new_run, report_markdown, validate_candidate


BRIEF = {"question": "Inspect a synthetic source and its supporting dictionary.", "mode": "demo",
         "required_columns": ["date"], "region": "", "start_date": "", "end_date": ""}


class ReportExportTests(unittest.TestCase):
    def test_failed_empty_audit_report_contains_curated_error_and_usage(self):
        run = new_run(BRIEF)
        run["status"] = "failed"
        run["error"] = "The four-minute run budget was reached. Partial observations are retained."
        run["usage"]["model_calls"] = 2
        before = copy.deepcopy(run)
        with patch.dict(service.RUNS, {run["id"]: run}, clear=True), TestClient(service.app) as client:
            response = client.get('/api/runs/' + run["id"] + '/report')
        self.assertEqual(response.status_code, 200)
        self.assertIn("## Run error", response.text)
        self.assertIn(run["error"], response.text)
        self.assertIn('"model_calls": 2', response.text)
        self.assertEqual(run, before)

    def test_unrecognized_provider_error_text_is_withheld(self):
        run = new_run(BRIEF)
        run["status"] = "failed"
        run["error"] = "Upstream exception Authorization: Bearer PRIVATE_REPORT_SENTINEL"
        report = report_markdown(run)
        self.assertIn("## Run error", report)
        self.assertIn("Raw error details were withheld.", report)
        self.assertNotIn("PRIVATE_REPORT_SENTINEL", report)
        self.assertNotIn("Authorization", report)

    def test_report_preserves_distinct_source_links_and_notes_literally(self):
        run = new_run(BRIEF)
        run["status"] = "completed"
        candidate = validate_candidate({"name": "Synthetic source", "format": "csv",
            "url": "https://example.org/data.csv", "source_url": "https://example.org/source",
            "evidence": [{"label": "Supporting [dictionary]", "url": "https://example.org/dictionary(v2)?a=1&b=2"}]},
            BRIEF, {"body": b"date\n2024-01-01\n"})
        candidate["evidence"][0]["notes"] = ["Definitions only; not an independent sample inspection.", "<script>alert('not markup')</script>"]
        run["candidates"] = [candidate]
        before = copy.deepcopy(run)
        report = report_markdown(run)
        self.assertIn("### Source evidence", report)
        self.assertIn(r"Supporting \[dictionary\]", report)
        self.assertIn("https://example.org/dictionary%28v2%29?a=1&b=2", report)
        self.assertIn("Definitions only; not an independent sample inspection.", report)
        self.assertNotIn("<script>", report)
        self.assertIn("&lt;script&gt;", report)
        self.assertEqual(run, before)

    def test_unsupported_evidence_urls_cannot_create_active_report_links(self):
        run = new_run(BRIEF)
        run["status"] = "completed"
        candidate = validate_candidate({"name": "Synthetic source", "format": "csv"}, BRIEF, {"body": b"date\n2024-01-01\n"})
        candidate["evidence"] = [{"label": "Untrusted reference", "url": "javascript:alert(1)"}]
        run["candidates"] = [candidate]
        report = report_markdown(run)
        self.assertIn("Untrusted reference", report)
        self.assertIn("no supported public source link recorded", report)
        self.assertNotIn("javascript:", report)


if __name__ == "__main__":
    unittest.main()
