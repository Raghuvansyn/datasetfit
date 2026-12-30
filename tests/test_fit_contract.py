"""Question-fit contracts are bounded data with explicitly inferred mappings."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fit_contract import check_contract, normalize_contract


def contract(kind="number", aliases=None):
    return {"fields": [{"concept": "Population", "columns": aliases or ["population", "pop"], "kind": kind}]}


class FitContractTests(unittest.TestCase):
    def test_absent_empty_and_malformed_contracts_cannot_claim_question_fit(self):
        for value in (None, {}, {"fields": []}, {"fields": "population"}, contract("unsupported")):
            with self.subTest(value=value):
                checks = check_contract(["flavour", "price"], [{"flavour": "vanilla", "price": "2"}], value)
                self.assertEqual(len(checks), 1)
                self.assertEqual(checks[0]["name"], "Question requirements")
                self.assertEqual(checks[0]["status"], "unknown")
                self.assertIn("Parseability alone", checks[0]["detail"])

    def test_unrelated_columns_reject_only_the_inspected_sample(self):
        checks = check_contract(["flavour", "price"], [{"flavour": "vanilla", "price": "2"}], contract())
        self.assertEqual(checks[0]["status"], "reject")
        self.assertIn("Model-inferred mapping", checks[0]["detail"])
        self.assertIn("inspected sample", checks[0]["detail"])
        self.assertIn("does not prove absence", checks[0]["detail"])

    def test_demo_contract_is_explicitly_labeled_and_cannot_enter_normalization(self):
        demo = {**contract(), "source": "demo_fixture"}
        result = check_contract(["population"], [{"population": "10"}], demo)[0]
        self.assertEqual(result["status"], "pass")
        self.assertIn("Synthetic demo mapping", result["detail"])
        self.assertEqual(demo["source"], "demo_fixture")
        with self.assertRaises(ValueError):
            normalize_contract(demo)

    def test_aliases_normalize_case_spaces_underscores_and_hyphens_only(self):
        for column in ("GDP PER CAPITA", "gdp_per_capita", "Gdp-per capita"):
            with self.subTest(column=column):
                checks = check_contract([column], [{column: "10.5"}], contract(aliases=["gdp per capita"]))
                self.assertEqual(checks[0]["status"], "pass")
        checks = check_contract(["population_total"], [{"population_total": "10"}], contract())
        self.assertEqual(checks[0]["status"], "reject")

    def test_ambiguous_aliases_do_not_silently_select_a_column(self):
        checks = check_contract(["population", "pop"], [{"population": "10", "pop": "unknown"}], contract())
        self.assertEqual(checks[0]["status"], "unknown")
        self.assertIn("ambiguous", checks[0]["detail"])

    def test_finite_numbers_preserve_zero_and_reject_units_booleans_nan_and_infinity(self):
        rows = [{"population": value} for value in ("0", "-1.25", "1e3", 0, 2.5, " ", None)]
        self.assertEqual(check_contract(["population"], rows, contract())[0]["status"], "pass")
        for value in ("12 people", "25%", "NaN", "Infinity", "-inf", True, False, float("nan"), float("inf")):
            with self.subTest(value=value):
                self.assertEqual(check_contract(["population"], [{"population": value}], contract())[0]["status"], "reject")
        mixed = check_contract(["population"], [{"population": "5"}, {"population": "5 people"}], contract())[0]
        self.assertEqual(mixed["status"], "partial")
        self.assertIn("1 of 2", mixed["detail"])

    def test_missing_values_are_unknown_and_text_does_not_claim_semantics(self):
        for kind in ("number", "text", "date", "any"):
            with self.subTest(kind=kind):
                self.assertEqual(check_contract(["population"], [{}, {"population": " "}], contract(kind))[0]["status"], "unknown")
                self.assertEqual(check_contract(["population"], [], contract(kind))[0]["status"], "unknown")
        text = check_contract(["population"], [{"population": "unrelated label"}], contract("text"))[0]
        self.assertEqual(text["status"], "pass")
        self.assertIn("semantic meaning", text["detail"])
        self.assertIn("unverified", text["detail"])

    def test_date_value_checks_include_years_without_claiming_coverage(self):
        for value in ("2007", "2007-06", "2007-06-02", "2007-06-02T12:00:00Z"):
            with self.subTest(value=value):
                result = check_contract(["year"], [{"year": value}], contract("date", ["year"]))[0]
                self.assertEqual(result["status"], "pass")
                self.assertIn("not requested time coverage", result["detail"])
        for value in ("0000", "2007-13", "2023-02-29", "tomorrow", True):
            with self.subTest(value=value):
                self.assertEqual(check_contract(["year"], [{"year": value}], contract("date", ["year"]))[0]["status"], "reject")

    def test_normalization_preserves_bounded_metadata_and_does_not_mutate_inputs(self):
        raw = {**contract(), "time_grain": "year", "date_columns": ["year"],
               "geography_columns": ["country"], "notes": ["Mapping needs user review."]}
        before = copy.deepcopy(raw)
        normalized = normalize_contract(raw)
        self.assertEqual(normalized["source"], "model_inferred")
        self.assertEqual(normalized["time_grain"], "year")
        self.assertEqual(normalized["date_columns"], ["year"])
        self.assertEqual(normalized["geography_columns"], ["country"])
        self.assertEqual(normalized["notes"], raw["notes"])
        check_contract(["population"], [{"population": "1"}], raw)
        self.assertEqual(raw, before)
        self.assertEqual(normalize_contract(normalized), normalized)

    def test_malformed_and_oversized_contracts_raise_curated_value_errors(self):
        invalid = [None, [], {}, {"fields": []}, {"fields": [contract()["fields"][0]] * 13},
                   {**contract(), "code": "do something"}, {**contract(), "source": "user_verified"},
                   {**contract(), "time_grain": "hour"}, {**contract(), "time_grain": []},
                   {**contract(), "date_columns": "date"}, {**contract(), "date_columns": ["date"] * 9},
                   {**contract(), "geography_columns": [""]}, {**contract(), "notes": ["n"] * 5},
                   {**contract(), "notes": ["n" * 251]}]
        for key, value in (("concept", ""), ("concept", "n" * 121), ("columns", []),
                           ("columns", ["x"] * 9), ("columns", ["x" * 121]),
                           ("columns", ["___"]), ("kind", {}), ("kind", "integer")):
            field = {**contract()["fields"][0], key: value}
            invalid.append({"fields": [field]})
        invalid += [{"fields": [{"concept": "Population", "columns": ["pop"]}]},
                    {"fields": [contract()["fields"][0], contract()["fields"][0]]}]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_contract(value)


if __name__ == "__main__":
    unittest.main()
