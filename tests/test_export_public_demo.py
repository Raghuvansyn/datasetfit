"""Static export checks use saved public evidence and fixtures; no live requests."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import export_public_demo as exporter


class PublicDemoExportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.source = self.base / "source"
        for name in ("static", "evidence"):
            (self.source / name).mkdir(parents=True)
        for name in ("index.html", "app.js", "styles.css"):
            shutil.copyfile(exporter.ROOT / "static" / name, self.source / "static" / name)
        for run_id in exporter.CAPTURED_RUN_IDS:
            name = f"run-{run_id}.json"
            shutil.copyfile(exporter.ROOT / "evidence" / name, self.source / "evidence" / name)
        # Unlisted source files and server secrets must never enter the export.
        (self.source / ".env").write_text("PRODUCK_API_KEY=PRIVATE_TEST_SENTINEL")
        (self.source / "app.py").write_text("PRIVATE_BACKEND_SENTINEL")
        self.output = self.base / "dist"

    def test_exports_only_reviewed_terminal_runs_and_shared_fixture_without_calls(self):
        originals = {p: p.read_bytes() for p in (self.source / "evidence").glob("*.json")}
        source_index = (self.source / "static/index.html").read_bytes()
        with patch("engine.fetch_public", side_effect=AssertionError("unexpected fetch")), \
             patch("safe_fetch.fetch_public", side_effect=AssertionError("unexpected fetch")), \
             patch.dict(os.environ, {"PRODUCK_API_KEY": "PRIVATE_TEST_SENTINEL"}):
            manifest = exporter.export_public_demo(self.output, self.source)
        self.assertEqual(manifest["sample_run_id"], exporter.SAMPLE_RUN_ID)
        self.assertEqual(len(manifest["runs"]), 4)
        self.assertFalse(manifest["safety"]["backend_included"])
        for path, body in originals.items():
            self.assertEqual(path.read_bytes(), body)
        self.assertEqual((self.source / "static/index.html").read_bytes(), source_index)
        page = (self.output / "index.html").read_text()
        self.assertLess(page.index('name="datasetfit-mode"'), page.index('src="/static/app.js"'))
        expected = {item["path"].lstrip("/") for item in manifest["files"]} | {"public-data/manifest.json"}
        self.assertEqual({p.relative_to(self.output).as_posix() for p in self.output.rglob("*") if p.is_file()}, expected)
        for item in manifest["files"]:
            body = (self.output / item["path"].lstrip("/")).read_bytes()
            self.assertEqual(hashlib.sha256(body).hexdigest(), item["sha256"])
            self.assertEqual(len(body), item["bytes"])
            self.assertNotIn(b"PRIVATE_TEST_SENTINEL", body)
            self.assertNotIn(b"PRIVATE_BACKEND_SENTINEL", body)
        by_id = {item["id"]: item for item in manifest["runs"]}
        for run_id in exporter.CAPTURED_RUN_IDS:
            run = json.loads((self.output / f"public-data/runs/{run_id}.json").read_text())
            original = json.loads(originals[self.source / "evidence" / f"run-{run_id}.json"])
            self.assertEqual(run["request"], original["request"])
            self.assertEqual(run["events"], original["events"])
            self.assertEqual(run["usage"], original["usage"])
            self.assertEqual(run["next_steps_version"], 1)
        delhi = by_id[exporter.CAPTURED_RUN_IDS[2]]
        self.assertEqual(delhi["status"], "partial")
        self.assertIsNone(delhi["downloads"]["loader"])
        self.assertFalse((self.output / f"public-data/runs/{delhi['id']}.py").exists())
        sample = json.loads((self.output / f"public-data/runs/{exporter.SAMPLE_RUN_ID}.json").read_text())
        self.assertEqual(sample["request"], exporter.SAMPLE_REQUEST)
        self.assertEqual(sample["mode"], "demo")
        self.assertEqual(sample["status"], "completed")
        self.assertEqual(sample["usage"]["mcp_calls"], 0)
        self.assertEqual(sample["usage"]["model_calls"], 0)
        loader = (self.output / by_id[exporter.SAMPLE_RUN_ID]["downloads"]["loader"]["path"].lstrip("/")).read_text()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(loader, "fixture_loader.py", "exec"), {})
        self.assertEqual(json.loads(out.getvalue()), sample["candidates"][0]["sample_rows"])

    def test_overwrite_requires_export_manifest_and_preserves_unrelated_files(self):
        self.output.mkdir()
        important = self.output / "notes.txt"
        important.write_text("keep this")
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            exporter.export_public_demo(self.output, self.source)
        self.assertEqual(important.read_text(), "keep this")
        important.unlink()
        first = exporter.export_public_demo(self.output, self.source)
        second = exporter.export_public_demo(self.output, self.source)
        self.assertEqual(first["captured_run_ids"], second["captured_run_ids"])
        important.write_text("keep this too")
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            exporter.export_public_demo(self.output, self.source)
        self.assertEqual(important.read_text(), "keep this too")

    def test_private_snapshot_field_is_rejected_before_output_is_written(self):
        path = self.source / "evidence" / f"run-{exporter.CAPTURED_RUN_IDS[0]}.json"
        run = json.loads(path.read_text())
        run["authorization"] = "Bearer PRIVATE_TEST_SENTINEL"
        path.write_text(json.dumps(run))
        with self.assertRaisesRegex(ValueError, "credential"):
            exporter.export_public_demo(self.output, self.source)
        self.assertFalse(self.output.exists())

    def test_source_and_symlink_destinations_cannot_be_replaced(self):
        with self.assertRaises(ValueError):
            exporter.export_public_demo(self.source, self.source)
        target = self.base / "kept"
        target.mkdir()
        self.output.symlink_to(target, target_is_directory=True)
        with self.assertRaises(ValueError):
            exporter.export_public_demo(self.output, self.source)
        self.assertTrue(target.is_dir())
        self.assertTrue(self.output.is_symlink())


if __name__ == "__main__":
    unittest.main()
