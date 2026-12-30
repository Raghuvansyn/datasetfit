"""Question interpretation and sample decisions; all model and data calls mocked."""
import asyncio
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import make_loader, new_run, report_markdown, validate_candidate
from mcp_gateway import prepare_contract

BRIEF = {"question": "Can I compare population by country each year?", "region": "India",
         "start_date": "2020-01-01", "end_date": "2024-12-31", "time_grain": "year",
         "required_columns": ["country", "population"], "mode": "live"}
CONTRACT = {"fields": [{"concept": "Population", "columns": ["population", "pop"], "kind": "number"}],
            "time_grain": "year", "date_columns": ["year"], "geography_columns": ["country"], "notes": []}


class QuestionFitTests(unittest.TestCase):
    def test_original_brief_is_detached_and_in_report(self):
        brief = {**BRIEF, "required_columns": list(BRIEF["required_columns"])}
        run = new_run(brief)
        brief["required_columns"].append("late_change")
        self.assertNotIn("late_change", run["request"]["required_columns"])
        report = report_markdown(run)
        for value in ["Original brief", "India", "2020-01-01", '"time_grain": "year"']:
            self.assertIn(value, report)

    def test_unrelated_parseable_sample_without_requirements_is_unknown(self):
        result = validate_candidate({"format": "csv"}, {**BRIEF, "required_columns": []},
                                    {"body": b"flavour,price\nvanilla,5\n"})
        self.assertEqual(result["fit"], "unknown")
        self.assertIn("relevance", result["reason"])

    def test_question_contract_rejects_unrelated_sample(self):
        result = validate_candidate({"format": "csv"}, {**BRIEF, "required_columns": []},
                                    {"body": b"flavour,price\nvanilla,5\n"}, CONTRACT)
        self.assertEqual(result["fit"], "reject")
        self.assertIn("model-interpreted", result["reason"])

    def test_old_first_rows_do_not_reject_entire_dataset(self):
        result = validate_candidate({"format": "csv"}, BRIEF,
                                    {"body": b"country,population,year\nIndia,100,1950\n"}, CONTRACT)
        self.assertEqual(result["fit"], "partial")
        dates = next(item for item in result["checks"] if item["name"] == "Requested time coverage")
        self.assertNotEqual(dates["status"], "reject")

    def test_interpretation_is_tool_free_and_usage_recorded(self):
        run = new_run(BRIEF)
        response = {"choices": [{"message": {"content": json.dumps(CONTRACT)}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        with patch("mcp_gateway.request_model", new=AsyncMock(return_value=response)) as model:
            asyncio.run(prepare_contract(run, BRIEF, {}))
        self.assertEqual(model.call_args.args[-1], [])
        self.assertEqual(run["analysis_contract"]["source"], "model_inferred")
        self.assertEqual(run["usage"]["model_calls"], 1)
        self.assertEqual(run["usage"]["total_tokens"], 15)

    def test_invalid_or_tool_call_interpretation_stays_unknown(self):
        for message in [{"content": "not JSON"}, {"content": "{}"},
                        {"content": json.dumps(CONTRACT), "tool_calls": [{"name": "execute"}]}]:
            run = new_run(BRIEF)
            with patch("mcp_gateway.request_model", new=AsyncMock(return_value={"choices": [{"message": message}]})):
                asyncio.run(prepare_contract(run, BRIEF, {}))
            self.assertIsNone(run["analysis_contract"])
            self.assertEqual(run["usage"]["mcp_calls"], 0)
            self.assertEqual(run["events"][-1]["status"], "partial")

    def test_loader_rejects_schema_drift_and_retains_brief(self):
        run = new_run(BRIEF)
        run["candidates"] = [{"fit": "partial", "columns": ["country", "population"],
                              "sample_rows": [{"country": "India", "population": "100"}],
                              "url": "https://example.org/sample.csv"}]
        namespace = {"__name__": "loader_test"}
        exec(compile(make_loader(run), "loader.py", "exec"), namespace)
        namespace["fetch_public"] = Mock(return_value={"body": b"country,total\nIndia,100\n"})
        with self.assertRaisesRegex(namespace["FetchError"], "schema changed"):
            namespace["load_sample"]()
        self.assertEqual(namespace["ORIGINAL_BRIEF"], run["request"])


if __name__ == "__main__":
    unittest.main()
