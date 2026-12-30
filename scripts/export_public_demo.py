#!/usr/bin/env python3
"""Export reviewed replay evidence and shared fixtures as a credential-free site."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import make_loader, new_run, report_markdown, run_demo
from next_steps import enrich_run

EXPORTER = "datasetfit-static-demo"
CAPTURED_RUN_IDS = (
    "a323adc79cc949be8bf87c51a3b569a8",
    "449a9b1b38024e25ab15b0aac87e6de6",
    "cd11d3da3d4444a2a9478a4ae0505288",
)
SAMPLE_RUN_ID = "00000000000000000000000000000001"
WORKSPACE = ROOT.parents[1] if ROOT.parent.name == "outputs" else ROOT
DEFAULT_OUTPUT = WORKSPACE / "work" / "datasetfit-public-site" / "dist"
SAMPLE_REQUEST = {
    "question": "Can I analyze daily temperatures in Delhi in January 2024 with population context?",
    "region": "Delhi", "start_date": "2024-01-01", "end_date": "2024-01-31",
    "required_columns": ["date", "city", "temperature", "population"],
    "time_grain": "day", "mode": "demo",
}
_PRIVATE_KEYS = {"api_key", "produck_api_key", "model_api_key", "authorization", "access_token",
                 "refresh_token", "password", "secret", "credentials"}


def assert_public(value: object) -> None:
    """Fail closed on credential-shaped fields in the allowlisted evidence."""
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).casefold() in _PRIVATE_KEYS:
                raise ValueError("Export evidence contains a private credential field.")
            assert_public(item)
    elif isinstance(value, list):
        for item in value:
            assert_public(item)
    elif isinstance(value, str) and (re.search(r"\bsk-[A-Za-z0-9_-]{16,}", value)
                                   or re.search(r"\bBearer\s+(?!\[REDACTED\])\S+", value, re.I)
                                   or "-----BEGIN PRIVATE KEY-----" in value):
        raise ValueError("Export evidence contains credential-shaped content.")


def read_public_file(path: Path, limit: int = 2_097_152) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Export source must be a bounded regular file: " + path.name)
    return path.read_bytes()


def check_output(output: Path, source_root: Path) -> None:
    if output.is_symlink() or output.resolve() == source_root.resolve() or output.resolve() in source_root.resolve().parents:
        raise ValueError("Output must not replace the source repository or its ancestors.")
    if not output.exists():
        return
    if not output.is_dir():
        raise ValueError("Output exists and is not an export directory.")
    if not any(output.iterdir()):
        return
    marker = output / "public-data" / "manifest.json"
    try:
        manifest = json.loads(read_public_file(marker))
        known = {item["path"].lstrip("/") for item in manifest["files"]}
        known.add("public-data/manifest.json")
        actual = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file() or p.is_symlink()}
        valid = manifest.get("exporter") == EXPORTER and manifest.get("schema_version") == 1 and actual == known
    except (OSError, ValueError, TypeError, KeyError):
        valid = False
    if not valid:
        raise ValueError("Refusing to overwrite a directory that is not an intact DatasetFit export.")


def export_public_demo(output: Path, source_root: Path = ROOT, live_url: str | None = None) -> dict:
    output, source_root = Path(output).absolute(), Path(source_root).resolve()
    check_output(output, source_root)
    runs = []
    for run_id in CAPTURED_RUN_IDS:
        raw = json.loads(read_public_file(source_root / "evidence" / f"run-{run_id}.json", 1_048_576))
        if (not isinstance(raw, dict) or raw.get("id") != run_id or raw.get("mode") != "live"
                or raw.get("status") not in {"completed", "partial", "failed"}
                or not isinstance(raw.get("candidates"), list)):
            raise ValueError("Invalid captured run snapshot: " + run_id)
        assert_public(raw)
        runs.append((enrich_run(raw), "captured_live_audit"))
    sample = new_run(SAMPLE_REQUEST)
    sample["id"] = SAMPLE_RUN_ID
    asyncio.run(run_demo(sample, SAMPLE_REQUEST))
    runs.append((enrich_run(sample), "synthetic_fixture"))

    files: dict[str, bytes] = {}
    index = read_public_file(source_root / "static" / "index.html").decode("utf-8")
    script = re.compile(r"(<script\b[^>]*\bsrc=[\"']/static/app\.js[\"'][^>]*>)", re.I)
    if len(script.findall(index)) != 1 or 'name="datasetfit-mode"' in index:
        raise ValueError("Expected one app script and an unmodified source index.")
    index = script.sub('<meta name="datasetfit-mode" content="public-demo">\n  ' + r'\1', index, count=1)
    if live_url:
        parsed = urlsplit(live_url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.query or any(char.isspace() for char in live_url)):
            raise ValueError("The live app link must be a credential-free HTTPS URL.")
        safe_url = html.escape(live_url, quote=True)
        index = index.replace('<strong>Public judge demo</strong>',
            '<strong>DatasetFit live app and captured evidence</strong><p><a class="button primary" href="' + safe_url + '">Open live app — ask your own question</a></p>')
        index = index.replace('<div class="form-footer">', '<div class="form-footer"><a class="button primary" href="' + safe_url + '#workspace">Run a fresh audit</a>', 1)
        index = index.replace('id="run-button" type="submit" disabled', 'id="run-button" type="submit" disabled hidden')
    files["index.html"] = index.encode()
    for name in ("app.js", "styles.css"):
        files["static/" + name] = read_public_file(source_root / "static" / name)

    def record(path: str, content: str) -> dict:
        files[path] = content.encode("utf-8")
        return {"path": "/" + path, "sha256": hashlib.sha256(files[path]).hexdigest(), "bytes": len(files[path])}

    manifest_runs = []
    for run, origin in runs:
        assert_public(run)
        prefix = "public-data/runs/" + run["id"]
        downloads = {
            "json": record(prefix + ".json", json.dumps(run, indent=2, ensure_ascii=False) + "\n"),
            "report": record(prefix + ".md", report_markdown(run) + "\n"),
            "loader": None,
        }
        try:
            loader = make_loader(run)
        except ValueError:
            pass
        else:
            downloads["loader"] = record(prefix + ".py", loader)
        manifest_runs.append({"id": run["id"], "mode": run["mode"], "status": run["status"],
                              "origin": origin, "downloads": downloads})
    manifest = {
        "exporter": EXPORTER, "schema_version": 1, "mode": "public-demo",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "live_app_url": live_url,
        "sample_run_id": SAMPLE_RUN_ID, "captured_run_ids": list(CAPTURED_RUN_IDS),
        "runs": manifest_runs,
        "safety": {"credentials_required": False, "credentials_embedded": False,
                   "backend_included": False, "export_makes_external_calls": False,
                   "notice": "Allowlisted public snapshots and synthetic fixtures only. Replays are not new live runs. "
                             "Downloaded live loaders fetch public data only when separately executed."},
        "files": [{"path": "/" + path, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
                  for path, body in sorted(files.items())],
    }
    files["public-data/manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".datasetfit-export-", dir=output.parent))
    backup = None
    try:
        for path, body in files.items():
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        check_output(output, source_root)
        if output.exists():
            backup = Path(tempfile.mkdtemp(prefix=".datasetfit-old-export-", dir=output.parent))
            backup.rmdir()
            output.rename(backup)
        try:
            stage.rename(output)
        except BaseException:
            if backup is not None:
                backup.rename(output)
                backup = None
            raise
        if backup is not None:
            shutil.rmtree(backup)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="Export directory (default: workspace work/datasetfit-public-site/dist).")
    parser.add_argument("--live-url", help="Optional HTTPS live app link; the exported evidence viewer stays static.")
    args = parser.parse_args()
    try:
        manifest = export_public_demo(args.output, live_url=args.live_url)
    except (OSError, ValueError) as error:
        parser.exit(1, "Export failed: " + str(error) + "\n")
    print(f"Exported {len(manifest['runs'])} public-demo runs to {args.output}")


if __name__ == "__main__":
    main()
