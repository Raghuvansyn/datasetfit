"""Sample coverage cannot substitute for whole-dataset time/geographic scope."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coverage_checks import coverage_checks


def temporal(columns, rows, request, contract=None):
    return coverage_checks(columns, rows, request, contract)[0]


def geography(columns, rows, request, contract=None):
    return coverage_checks(columns, rows, request, contract)[1]


class CoverageChecksTests(unittest.TestCase):
    def test_old_bounded_sample_nonoverlap_is_unknown_not_rejection(self):
        rows = [{"year": str(year)} for year in range(1800, 2000)]
        result = temporal(["year"], rows, {"start_date": "2020-01-01", "end_date": "2024-12-31"})
        self.assertEqual(result["status"], "unknown")
        self.assertIn("0 of 200", result["detail"])
        self.assertIn("non-overlap does not reject", result["detail"])

    def test_year_values_are_intervals_and_report_observed_grain(self):
        result = temporal(["year"], [{"year": "2024"}],
                          {"start_date": "2024-04-01", "end_date": "2024-04-30", "time_grain": "year"})
        self.assertEqual(result["status"], "pass")
        self.assertIn("1 of 1", result["detail"])
        self.assertIn("Observed temporal grain: year", result["detail"])
        self.assertIn("2024-12-31", result["detail"])

    def test_month_values_use_calendar_month_end_including_leap_day(self):
        result = temporal(["period"], [{"period": "2024-02"}],
                          {"start_date": "2024-02-29", "end_date": "2024-02-29", "time_grain": "month"})
        self.assertEqual(result["status"], "pass")
        self.assertIn("1 of 1", result["detail"])
        self.assertIn("Observed temporal grain: month", result["detail"])
        self.assertIn("2024-02-29", result["detail"])

    def test_daily_request_against_yearly_data_is_partial(self):
        result = temporal(["year"], [{"year": 2024}], {"time_grain": "day"})
        self.assertEqual(result["status"], "partial")
        self.assertIn("coarser", result["detail"])
        self.assertIn("day (explicit)", result["detail"])

    def test_no_time_constraint_does_not_invent_a_passing_check(self):
        result = temporal(["date"], [{"date": "2024-02-29"}], {})
        self.assertEqual(result["status"], "unknown")
        self.assertTrue(result["detail"].startswith("No requested time constraint."))

    def test_default_unspecified_uses_labeled_inference_and_real_choice_overrides_it(self):
        contract = {"time_grain": "day", "date_columns": ["event_bucket"]}
        inferred = temporal(["event_bucket"], [{"event_bucket": "2024-02"}], {}, contract)
        self.assertEqual(inferred["status"], "partial")
        self.assertIn("inferred from the analysis contract", inferred["detail"])
        unspecified = temporal(["event_bucket"], [{"event_bucket": "2024-02"}], {"time_grain": "unspecified"}, contract)
        self.assertEqual(unspecified["status"], "partial")
        self.assertIn("day (inferred from the analysis contract)", unspecified["detail"])
        explicit = temporal(["event_bucket"], [{"event_bucket": "2024-02"}], {"time_grain": "month"}, contract)
        self.assertEqual(explicit["status"], "pass")
        self.assertIn("month (explicit)", explicit["detail"])

    def test_invalid_years_days_and_months_are_not_accepted(self):
        rows = [{"date": value} for value in ["0000", "10000", "2024-13", "2023-02-29", "2024-01-01T99:00:00", True]]
        result = temporal(["date"], rows, {"time_grain": "day"})
        self.assertEqual(result["status"], "unknown")
        extremes = temporal(["year"], [{"year": 1}, {"year": "9999"}], {"time_grain": "year"})
        self.assertEqual(extremes["status"], "pass")
        self.assertIn("0001-01-01", extremes["detail"])
        self.assertIn("9999-12-31", extremes["detail"])

    def test_iso_timestamp_is_a_day_observation_but_invalid_request_is_unknown(self):
        rows = [{"timestamp": "2024-02-29T12:30:00Z"}]
        result = temporal(["timestamp"], rows, {"start_date": "2024-02-29", "time_grain": "day"})
        self.assertEqual(result["status"], "pass")
        self.assertIn("Observed temporal grain: day", result["detail"])
        invalid = temporal(["timestamp"], rows, {"start_date": "2024-02-30"})
        self.assertEqual(invalid["status"], "unknown")

    def test_derivative_year_does_not_create_overlap_outside_the_precise_date(self):
        result = temporal(["date", "year"], [{"date": "2024-01-01", "year": "2024"}],
                          {"start_date": "2024-06-01", "end_date": "2024-06-30", "time_grain": "day"})
        self.assertEqual(result["status"], "unknown")
        self.assertIn("0 of 1", result["detail"])
        self.assertIn("Observed temporal grain: day.", result["detail"])
        self.assertNotIn("coarser", result["detail"])

    def test_matching_year_and_month_do_not_downgrade_daily_observations(self):
        result = temporal(["date", "year", "month"],
                          [{"date": "2024-06-15", "year": "2024", "month": "2024-06"}],
                          {"start_date": "2024-06-01", "end_date": "2024-06-30", "time_grain": "day"})
        self.assertEqual(result["status"], "pass")
        self.assertIn("1 of 1", result["detail"])
        self.assertIn("Observed temporal grain: day.", result["detail"])
        self.assertNotIn("coarser", result["detail"])

    def test_incompatible_dates_or_years_are_ambiguous_not_overlap_evidence(self):
        examples = [(["date", "year"], {"date": "2024-06-15", "year": "2023"}),
                    (["date", "month"], {"date": "2024-06-15", "month": "2024-01"}),
                    (["start_date", "end_date"], {"start_date": "2024-06-01", "end_date": "2024-06-30"})]
        for columns, row in examples:
            with self.subTest(row=row):
                result = temporal(columns, [row],
                                  {"start_date": "2024-06-01", "end_date": "2024-06-30", "time_grain": "day"})
                self.assertEqual(result["status"], "unknown")
                self.assertIn("1 rows contain conflicting time columns", result["detail"])
                self.assertNotIn("1 of 1", result["detail"])

    def test_ambiguous_rows_are_excluded_while_valid_rows_remain_partial_evidence(self):
        result = temporal(["date", "year"],
                          [{"date": "2024-06-15", "year": "2024"}, {"date": "2024-06-15", "year": "2023"}],
                          {"start_date": "2024-06-01", "end_date": "2024-06-30", "time_grain": "day"})
        self.assertEqual(result["status"], "partial")
        self.assertIn("1 of 1 rows with unambiguous time values", result["detail"])
        self.assertIn("1 rows contain conflicting time columns", result["detail"])

    def test_region_substrings_and_arbitrary_notes_do_not_establish_geography(self):
        rows = [{"city": "Indianapolis", "notes": "India"}, {"city": "Mumbai", "notes": "India"}]
        result = geography(["city", "notes"], rows, {"region": "India"})
        self.assertEqual(result["status"], "unknown")
        only_notes = geography(["notes"], [{"notes": "India"}], {"region": "India"})
        self.assertEqual(only_notes["status"], "unknown")
        self.assertIn("arbitrary text", only_notes["detail"])

    def test_geography_exact_normalized_match_is_partial_and_supports_contract_columns(self):
        rows = [{"study_place": "  NEW\u00a0DELHI  "}]
        result = geography(["study_place"], rows, {"region": "new delhi"}, {"geography_columns": ["study_place"]})
        self.assertEqual(result["status"], "partial")
        self.assertIn("1 of 1", result["detail"])
        self.assertIn("does not establish geographic identity", result["detail"])

    def test_missing_geographic_rows_are_unknown_not_rejected(self):
        result = geography(["country_name"], [{"country_name": "France"}], {"region": "India"})
        self.assertEqual(result["status"], "unknown")
        self.assertIn("absence does not reject", result["detail"])

    def test_return_contract_contains_only_named_status_and_detail(self):
        result = coverage_checks([], [], {})
        self.assertEqual(len(result), 2)
        self.assertEqual([item["name"] for item in result], ["Requested time coverage", "Requested geography"])
        self.assertTrue(all(set(item) == {"name", "status", "detail"} for item in result))
        self.assertTrue(all(item["status"] == "unknown" for item in result))


if __name__ == "__main__":
    unittest.main()
