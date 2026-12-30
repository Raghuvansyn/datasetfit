"""Exported live loaders must validate the same bounded samples as the app."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import make_loader, parse_sample
from safe_fetch import FetchError


class LoaderParserTests(unittest.TestCase):
    def exported_namespace(self):
        run = {"mode": "live", "candidates": [{"fit": "partial", "sample_rows": [{"a": "1"}],
                                              "url": "https://example.org/public-sample"}]}
        namespace = {"__name__": "loader_test"}
        exec(compile(make_loader(run), "exported_live_loader.py", "exec"), namespace)
        return namespace

    def test_live_loader_matches_csv_and_flat_json_normalization(self):
        samples = [b"a,b\n0,False\n1,Delhi\n",
                   json.dumps({"data": [{"a": 0, "b": False}, {"a": None, "city": "Delhi"}]}).encode()]
        for body in samples:
            with self.subTest(body=body):
                namespace = self.exported_namespace()
                fetch = Mock(return_value={"body": body, "truncated": False})
                namespace["fetch_public"] = fetch
                self.assertEqual(namespace["load_sample"](), parse_sample(body, ""))
                fetch.assert_called_once_with("https://example.org/public-sample")

    def test_live_loader_rejects_the_same_invalid_and_truncated_records(self):
        samples = [(b'a,b\n1,"Delhi\npartial', True), (b"a,a\n1,2\n", False),
                   (b'[{"a":{"nested":1}}]', False), (b'[{"a":1}]', True)]
        for body, truncated in samples:
            with self.subTest(body=body, truncated=truncated):
                namespace = self.exported_namespace()
                namespace["fetch_public"] = Mock(return_value={"body": body, "truncated": truncated})
                with self.assertRaises(FetchError) as app_error:
                    parse_sample(body, "", truncated)
                with self.assertRaises(namespace["FetchError"]) as loader_error:
                    namespace["load_sample"]()
                self.assertEqual(str(loader_error.exception), str(app_error.exception))


if __name__ == "__main__":
    unittest.main()
