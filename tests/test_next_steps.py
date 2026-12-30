"""Advice and API checks use recorded/synthetic evidence; no live service calls."""
import copy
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
from engine import new_run, report_markdown, validate_candidate
from next_steps import candidate_next_steps, enrich_run


BRIEF = {"question": "Compare daily temperatures in Delhi for January 2024.", "region": "Delhi",
         "start_date": "2024-01-01", "end_date": "2024-01-31", "time_grain": "day",
         "required_columns": ["date", "city", "temperature"], "mode": "demo"}


def sample(body, *, brief=None, contract=None):
    return validate_candidate({"name": "Synthetic test sample", "format": "csv"},
                              BRIEF if brief is None else brief, {"body": body}, contract)


def step_with(steps, identifier):
    return next(item for item in steps if item["id"] == identifier)


class NextStepTests(unittest.TestCase):
    def test_sample_time_and_geographic_absence_suggests_focused_inspection(self):
        candidate = sample(b"date,city,temperature\n1950-01-01,Mumbai,20\n")
        steps = candidate_next_steps(candidate)
        advice = step_with(steps, "inspect-representative-sample")
        self.assertEqual({item["check"] for item in advice["evidence"]}, {"Requested time coverage", "Requested geography"})
        self.assertIn("do not rule out the complete dataset", advice["action"])
        self.assertIn("filtered or representative sample", advice["action"])
        self.assertFalse(advice["changes_question"])
        self.assertEqual(candidate["fit"], "partial")

    def test_coarser_precision_offers_preserved_goal_and_explicit_question_change(self):
        brief = {**BRIEF, "required_columns": ["year", "temperature"], "region": ""}
        candidate = sample(b"year,temperature\n2000,20\n2005,22\n", brief=brief)
        steps = candidate_next_steps(candidate)
        preserve = step_with(steps, "preserve-time-goal")
        revision = step_with(steps, "compare-observation-times")
        self.assertIn("daily", preserve["title"])
        self.assertFalse(preserve["changes_question"])
        self.assertTrue(revision["changes_question"])
        self.assertIn("explicitly revise the brief", revision["action"])
        self.assertIn("Year precision alone does not establish annual sampling", revision["action"])
        for step in (preserve, revision):
            self.assertNotIn("five-year", step["action"])
            self.assertNotIn("every year", step["action"])
            self.assertEqual(step["evidence"][0]["check"], "Requested time coverage")

    def test_missing_explicit_fields_are_not_silently_relaxed(self):
        candidate = sample(b"date,city\n2024-01-01,Delhi\n")
        advice = step_with(candidate_next_steps(candidate), "verify-required-fields")
        self.assertFalse(advice["changes_question"])
        self.assertIn("Keep the explicit requirements", advice["action"])
        self.assertEqual(advice["evidence"][0]["status"], "reject")
        self.assertIn("temperature", advice["evidence"][0]["detail"])

    def test_gapminder_source_restriction_survives_time_and_field_advice(self):
        path = Path(service.ROOT) / "evidence" / "run-449a9b1b38024e25ab15b0aac87e6de6.json"
        saved = json.loads(path.read_text())
        original_brief = copy.deepcopy(saved["request"])
        self.assertIn("Do not substitute another dataset", original_brief["question"])
        cases = [("preserve-time-goal", None),
                 ("verify-required-fields", {"name": "Required columns", "status": "reject", "detail": "Missing: lifeExp"}),
                 ("review-question-mapping", {"name": "Question requirement: Life expectancy", "status": "unknown", "detail": "The inferred mapping remains unverified."})]
        for identifier, check in cases:
            with self.subTest(identifier=identifier):
                run = copy.deepcopy(saved)
                if check:
                    run["candidates"][0]["checks"] = [item for item in run["candidates"][0]["checks"] if item["name"] != check["name"]] + [check]
                response = enrich_run(run)
                advice = step_with(response["candidates"][0]["next_steps"], identifier)
                self.assertIn("source restrictions", advice["action"])
                self.assertIn("report that limitation", advice["action"])
                self.assertIn("requires your explicit choice", advice["action"])
                self.assertFalse(advice["changes_question"])
                self.assertEqual(response["request"], original_brief)
                self.assertEqual(run["request"], original_brief)

    def test_all_missing_values_require_mapping_and_origin_review_before_cleaning(self):
        contract = {"fields": [{"concept": "Temperature", "columns": ["temperature"], "kind": "number"}]}
        candidate = sample(b"date,city,temperature\n2024-01-01,Delhi,\n2024-01-02,Delhi,\n", contract=contract)
        steps = candidate_next_steps(candidate)
        mapping = step_with(steps, "review-question-mapping")
        cleaning = step_with(steps, "investigate-missing-duplicates")
        self.assertEqual(mapping["evidence"][0]["status"], "unknown")
        self.assertIn("do not automatically drop duplicates or impute", cleaning["action"])
        self.assertFalse(cleaning["changes_question"])

    def test_duplicate_rows_require_definition_review_not_automatic_deduplication(self):
        candidate = sample(b"date,city,temperature\n2024-01-01,Delhi,20\n2024-01-01,Delhi,20\n")
        advice = step_with(candidate_next_steps(candidate), "investigate-missing-duplicates")
        self.assertEqual(advice["evidence"][0]["check"], "Duplicate rows")
        self.assertIn("observation unit", advice["action"])
        self.assertNotIn("deleted", advice["action"])

    def test_malformed_and_unavailable_samples_suggest_an_inspectable_download(self):
        malformed = sample(b"<html>not a table</html>")
        unavailable = validate_candidate({"name": "Unavailable"}, BRIEF)
        for candidate in (malformed, unavailable):
            with self.subTest(reason=candidate["reason"]):
                steps = candidate_next_steps(candidate)
                self.assertEqual([item["id"] for item in steps], ["inspect-download"])
                self.assertEqual(steps[0]["evidence"][0]["check"], "Parseable sample")
                self.assertIn("No replacement URL or successful download is assumed", steps[0]["action"])

    def test_passing_checks_still_require_context_and_full_coverage_review(self):
        contract = {"fields": [{"concept": "Temperature", "columns": ["temperature"], "kind": "number"}]}
        candidate = sample(b"date,city,temperature\n2024-01-01,Delhi,20\n", contract=contract)
        advice = step_with(candidate_next_steps(candidate), "verify-source-context")
        self.assertIn("units", advice["action"])
        self.assertIn("licensing", advice["action"])
        self.assertFalse(advice["changes_question"])

    def test_advice_ignores_untrusted_actions_urls_and_secret_bearing_provider_text(self):
        candidate = sample(b"date,city\n2024-01-01,Delhi\n")
        candidate.update(url="https://example.org/?token=PRIVATE_SOURCE_SECRET", reason="PRIVATE_ERROR_SECRET",
                         next_steps=[{"action": "Automatically publish invented repaired data"}])
        candidate["checks"].append({"name": "Published claims", "status": "unknown", "detail": "PRIVATE_CLAIM_SECRET"})
        required = next(item for item in candidate["checks"] if item["name"] == "Required columns")
        required["detail"] += "; api_key=PRIVATE_CHECK_SECRET; https://example.org/private"
        advice = json.dumps(candidate_next_steps(candidate))
        for forbidden in ("PRIVATE_SOURCE_SECRET", "PRIVATE_ERROR_SECRET", "PRIVATE_CLAIM_SECRET", "PRIVATE_CHECK_SECRET", "https://", "Automatically publish"):
            self.assertNotIn(forbidden, advice)

    def test_advice_is_deterministic_bounded_and_backed_by_recorded_checks(self):
        candidate = sample(b"year,city\n2000,Mumbai\n2000,Mumbai\n")
        steps = candidate_next_steps(candidate)
        self.assertEqual(steps, candidate_next_steps(candidate))
        self.assertLessEqual(len(steps), 4)
        self.assertEqual(len({step["id"] for step in steps}), len(steps))
        known = {item["name"] for item in candidate["checks"]}
        for step in steps:
            self.assertEqual(set(step), {"id", "title", "reason", "action", "evidence", "changes_question"})
            self.assertLessEqual(len(step["evidence"]), 3)
            self.assertTrue(all(item["check"] in known for item in step["evidence"]))

    def test_response_copy_preserves_exact_brief_and_never_mutates_recorded_run(self):
        run = new_run(copy.deepcopy(BRIEF))
        run["candidates"] = [sample(b"date,city,temperature\n1950-01-01,Mumbai,20\n")]
        before = copy.deepcopy(run)
        with patch("engine.fetch_public") as fetch:
            response = enrich_run(run)
            report = report_markdown(run)
        fetch.assert_not_called()
        self.assertEqual(run, before)
        self.assertEqual(response["request"], before["request"])
        self.assertEqual(response["next_steps_version"], 1)
        self.assertIn("not new findings", response["next_steps_notice"])
        self.assertIn("What can I do instead?", report)
        self.assertIn(response["candidates"][0]["next_steps"][0]["title"], report)
        self.assertIn(json.dumps(before["request"], indent=2), report)
        response["request"]["required_columns"].append("changed only in response")
        self.assertEqual(run, before)

    def test_legacy_replay_is_enriched_without_rewriting_or_inventing_a_brief(self):
        path = Path(service.ROOT) / "evidence" / "autonomous-live-run.json"
        before = path.read_bytes()
        saved = json.loads(before)
        self.assertNotIn("request", saved)
        with patch.dict(service.RUNS, {}, clear=True), TestClient(service.app) as client:
            response = client.get("/api/runs/" + saved["id"])
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["next_steps_version"], 1)
            self.assertTrue(result["candidates"][0]["next_steps"])
            self.assertNotIn("request", result)
            self.assertEqual(result["question"], saved["question"])
            self.assertEqual(service.RUNS, {})
            report = client.get("/api/runs/" + saved["id"] + "/report")
            self.assertIn("What can I do instead?", report.text)
            self.assertEqual(service.RUNS, {})
        self.assertEqual(path.read_bytes(), before)

    def test_demo_and_live_api_results_have_response_only_advice(self):
        async def synthetic_live(run, request):
            run["candidates"] = [sample(b"date,city,temperature\n2024-01-01,Delhi,20\n", brief=request)]
            run["status"] = "completed"

        for mode in ("demo", "live"):
            with self.subTest(mode=mode), patch.dict(os.environ, {}, clear=True), \
                 patch.dict(service.RUNS, {}, clear=True), patch("app.ready", return_value=True), \
                 patch("app.live_run", side_effect=synthetic_live), TestClient(service.app) as client:
                submitted = client.post("/api/runs", json={**BRIEF, "mode": mode})
                self.assertEqual(submitted.status_code, 202)
                self.assertEqual(submitted.json()["next_steps_version"], 1)
                identifier = submitted.json()["id"]
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline:
                    result = client.get("/api/runs/" + identifier).json()
                    if result["status"] == "completed":
                        break
                    time.sleep(0.02)
                self.assertEqual(result["status"], "completed")
                self.assertTrue(all(item["next_steps"] for item in result["candidates"]))
                stored = copy.deepcopy(service.RUNS[identifier])
                self.assertNotIn("next_steps_version", stored)
                self.assertTrue(all("next_steps" not in item for item in stored["candidates"]))
                client.get("/api/runs/" + identifier)
                client.get("/api/runs/" + identifier + "/report")
                self.assertEqual(service.RUNS[identifier], stored)


if __name__ == "__main__":
    unittest.main()
