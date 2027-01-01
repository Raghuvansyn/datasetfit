"""DatasetFit report assembly and deterministic sample validation."""
from __future__ import annotations

import asyncio
from copy import deepcopy
import csv
from datetime import datetime, timezone
import inspect
import io
import json
from html import escape
from pathlib import Path
import re
import time
from urllib.parse import quote, unquote, urlsplit
import uuid

from safe_fetch import FetchError, fetch_public
from coverage_checks import coverage_checks
from fit_contract import check_contract
from next_steps import enrich_run

MAX_ROWS = 200
MAX_COLUMNS = 60
MAX_CANDIDATES = 3


def text(value: object, limit: int | None = 800) -> str:
    return ("" if value is None else str(value))[:limit]


def bounded_list(value: object, limit: int) -> list:
    return value[:limit] if isinstance(value, list) else []


def valid_web_url(value: object) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    candidate = value
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password:
            return candidate
    except ValueError:
        pass
    return ""


def github_raw_sample_url(url: str) -> str:
    """Use GitHub's raw view of the same CSV/JSON file, without guessing a ref.

    Preserve the entire ref/file suffix so GitHub resolves it. Unknown hosts,
    queries, encoded separators, and ambiguous path components stay unchanged.
    This only chooses a transport URL; fetch_public still validates every hop.
    """
    try:
        parsed = urlsplit(url)
    except ValueError:
        return url
    if (parsed.scheme != "https" or parsed.netloc.lower() != "github.com"
            or parsed.query not in {"", "raw=true"}
            or not url.isascii() or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url)):
        return url
    parts = parsed.path.split("/")
    if (len(parts) < 6 or parts[0] or parts[3] != "blob"
            or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts[1:3])):
        return url
    for part in parts[1:]:
        if re.search(r"%(?![0-9A-Fa-f]{2})", part):
            return url
        decoded = unquote(part)
        if (not decoded or decoded in {".", ".."}
                or any(char in "/\\%" or ord(char) < 32 or ord(char) == 127 for char in decoded)):
            return url
    if not unquote(parts[-1]).lower().endswith((".csv", ".json")):
        return url
    parts[3] = "raw"
    return "https://github.com" + "/".join(parts)


def new_run(request: dict) -> dict:
    return {"id": uuid.uuid4().hex, "status": "pending", "mode": request["mode"],
            "validation_version": 2,
            "request": deepcopy({key: request.get(key, [] if key == "required_columns" else "unspecified" if key == "time_grain" else "")
                                 for key in ("question", "region", "start_date", "end_date", "required_columns", "time_grain", "mode")}),
            "question": request["question"], "summary": "", "candidates": [], "events": [],
            "usage": {"input_tokens": None, "output_tokens": None, "total_tokens": None,
                      "model_calls": 0, "mcp_calls": 0, "sample_fetches": 0, "cost_usd": None,
                      "token_usage_source": "not_reported", "produck_credits": None,
                      "token_usage_complete": None, "multi_service_verified": None}, "error": None}


def event(run: dict, stage: str, message: str, *, provider: str = "DatasetFit", tool: str = "",
          status: str = "ok", duration_ms: float = 0) -> None:
    run["events"].append({"timestamp": datetime.now(timezone.utc).isoformat(), "stage": stage,
                          "message": message, "provider": provider, "tool": tool,
                          "status": status, "duration_ms": round(duration_ms, 2)})


def parse_sample(body: bytes, kind: str, truncated: bool = False) -> tuple[list[str], list[dict]]:
    try:
        decoded = body.decode("utf-8-sig")
        if kind == "json" or decoded.lstrip().startswith(("[", "{")):
            if truncated:
                raise FetchError("The JSON exceeds the sample limit; a complete bounded JSON sample is required.")
            data = json.loads(decoded)
            if isinstance(data, dict):
                data = next((data[key] for key in ("data", "results", "records")
                             if isinstance(data.get(key), list)), None)
            if not isinstance(data, list) or not data or not all(isinstance(row, dict) for row in data[:MAX_ROWS]):
                raise FetchError("JSON must contain a nonempty array of flat records.")
            rows = data[:MAX_ROWS]
            columns = list(dict.fromkeys(str(key) for row in rows for key in row))
        else:
            if decoded.lstrip().lower().startswith(("<!doctype", "<html")):
                raise FetchError("The link returned an HTML page instead of CSV or JSON data.")
            if truncated:
                decoded = decoded.rsplit("\n", 1)[0]
            reader = csv.DictReader(io.StringIO(decoded), strict=True)
            columns = list(reader.fieldnames or [])
            if not columns or len(columns) > MAX_COLUMNS or len(set(columns)) != len(columns):
                raise FetchError("CSV headers are empty, duplicated, or exceed the column limit.")
            rows = []
            for index, row in enumerate(reader):
                if index >= MAX_ROWS:
                    break
                if None in row:
                    raise FetchError("A CSV row has more cells than its header.")
                rows.append(row)
        if not rows:
            raise FetchError("The sample has no data rows.")
        if not columns or len(columns) > MAX_COLUMNS or any(not column.strip() or len(column) > 120 for column in columns):
            raise FetchError("Headers must be nonempty, at most 120 characters, and at most 60 columns.")
        if any(isinstance(value, (dict, list)) for row in rows for value in row.values()):
            raise FetchError("Nested JSON records are outside this flat-table MVP.")
        return columns, [
            {key: text(value, None) for key, value in row.items() if key in columns}
            for row in rows]
    except (UnicodeError, json.JSONDecodeError, csv.Error):
        raise FetchError("The sample could not be parsed as UTF-8 CSV or JSON.") from None


def validate_candidate(raw: dict, request: dict, sample: dict | None = None, contract: dict | None = None) -> dict:
    candidate = {"id": uuid.uuid4().hex[:12], "name": text(raw.get("name"), 140) or "Unnamed candidate",
                 "url": valid_web_url(raw.get("url")), "source_url": valid_web_url(raw.get("source_url")),
                 "fit": "unknown", "fit_scope": "inspected_sample", "reason": "Sample not inspected.", "columns": [], "sample_rows": [],
                 "checks": [], "evidence": [], "license": text(raw.get("license"), 250) or "Unknown",
                 "limitations": ["Sample checks do not verify the complete dataset."]}
    for source in bounded_list(raw.get("evidence"), 6):
        if isinstance(source, dict) and (url := valid_web_url(source.get("url"))):
            candidate["evidence"].append({"label": text(source.get("label"), 160) or "Source", "url": url})
    candidate["checks"].append({"name": "Published claims", "status": "unknown",
                                 "detail": text(raw.get("claims"), 650) or "No corroborated metadata supplied."})
    candidate["limitations"].extend(text(item, 250) for item in bounded_list(raw.get("limitations"), 3))
    if sample is None:
        candidate["checks"].append({"name": "Parseable sample", "status": "unknown", "detail": "No sample was inspected."})
        return candidate
    try:
        columns, rows = parse_sample(sample["body"], text(raw.get("format"), 10), sample.get("truncated", False))
        candidate["columns"] = columns
        candidate["sample_rows"] = [{key: value[:240] for key, value in row.items()} for row in rows[:5]]
        if any(len(value) > 240 for row in rows[:5] for value in row.values()):
            candidate["limitations"].append("Preview cells are shortened to 240 characters; checks use complete values within the bounded download.")
        candidate["checks"].append({"name": "Parseable sample", "status": "pass", "detail": f"Inspected {len(rows)} rows and {len(columns)} columns."})
        required = request.get("required_columns", [])
        missing = [column for column in required if column.casefold() not in {name.casefold() for name in columns}]
        candidate["checks"].append({"name": "Required columns", "status": "reject" if missing else "pass" if required else "unknown",
                                    "detail": "Missing: " + ", ".join(missing) if missing else "All explicitly requested columns are present in the inspected sample." if required else "No explicit column names were requested; parseability alone cannot establish relevance."})
        contract_checks = check_contract(columns, rows, contract)
        candidate["checks"].extend(contract_checks)
        empty = sum(row.get(column, "") == "" for row in rows for column in columns)
        cells = len(rows) * len(columns)
        candidate["checks"].append({"name": "Missing values", "status": "partial" if empty else "pass",
                                    "detail": f"{empty} of {cells} inspected cells are empty; this is sample-only."})
        identical = len(rows) - len({json.dumps(row, sort_keys=True) for row in rows})
        candidate["checks"].append({"name": "Duplicate rows", "status": "partial" if identical else "pass",
                                    "detail": f"{identical} identical rows in the inspected sample; primary-key uniqueness was not inferred."})
        candidate["checks"].extend(coverage_checks(columns, rows, request, contract))
        contract_rejected = any(check["status"] == "reject" for check in contract_checks)
        requirements_available = bool(required or contract and contract.get("fields"))
        candidate["fit"] = "reject" if missing or contract_rejected else "partial" if requirements_available else "unknown"
        candidate["reason"] = ("Inspected sample is missing explicitly required fields." if missing else
                               "Inspected sample does not satisfy a model-interpreted requirement; review the interpretation and mappings." if contract_rejected else
                               "Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review." if requirements_available else
                               "The sample is parseable, but its relevance to the question is unverified. Add required fields or review an interpreted brief.")
        if sample.get("truncated"):
            candidate["limitations"].append("Download was capped at 256 KiB; only complete CSV lines were inspected.")
        candidate["sample_row_count"] = len(rows)
    except FetchError as error:
        candidate["fit"], candidate["reason"] = "reject", str(error)
        candidate["checks"].append({"name": "Parseable sample", "status": "reject", "detail": str(error)})
    return candidate


FIXTURES = [
    {"name": "Illustrative city observations", "url": "https://example.org/fixtures/city-observations.csv", "source_url": "https://example.org/fixtures", "format": "csv", "license": "Synthetic fixture; not a real published dataset", "claims": "Fixture designed to demonstrate the inspection flow.", "body": b"date,city,temperature,population\n2024-01-01,Delhi,18,30000000\n2024-01-02,Delhi,19,30000000\n2024-01-03,Delhi,20,30000000\n"},
    {"name": "Illustrative incomplete measurements", "url": "https://example.org/fixtures/incomplete.csv", "source_url": "https://example.org/fixtures", "format": "csv", "license": "Synthetic fixture", "body": b"date,city,temperature\n2024-01-01,Delhi,18\n2024-01-02,Delhi,\n2024-01-02,Delhi,\n"},
    {"name": "Illustrative unavailable download", "url": "https://example.org/fixtures/missing.csv", "source_url": "https://example.org/fixtures", "format": "csv", "license": "Unknown", "unavailable": True},
]


async def run_demo(run: dict, request: dict) -> None:
    run["status"] = "running"
    run["analysis_contract"] = {"source": "demo_fixture", "fields": [
        {"concept": "Observation date", "columns": ["date"], "kind": "date"},
        {"concept": "City", "columns": ["city"], "kind": "text"},
        {"concept": "Temperature", "columns": ["temperature"], "kind": "number"},
        {"concept": "Population context", "columns": ["population"], "kind": "number"}],
        "time_grain": "day", "date_columns": ["date"], "geography_columns": ["city"],
        "notes": ["Fixed demonstration requirements, not an AI interpretation of a custom question."]}
    event(run, "demo", "Fixture mode: no model, Produck, or external data calls are made.")
    for raw in FIXTURES:
        await asyncio.sleep(0.25)
        if raw.get("unavailable"):
            candidate = validate_candidate(raw, request, contract=run["analysis_contract"])
            candidate["reason"] = "Simulated unavailable download; no live request was attempted."
            candidate["limitations"].append("Synthetic failure fixture.")
            event(run, "sample", "Simulated unavailable sample handled without invented rows.", status="partial")
        else:
            candidate = validate_candidate(raw, request, {"body": raw["body"], "truncated": False}, run["analysis_contract"])
            event(run, "sample", "Synthetic sample inspected with the same parser as live data.")
        candidate["limitations"].insert(0, "DEMO FIXTURE: invented data, not a live source or competition evidence.")
        run["candidates"].append(candidate)
    run["status"] = "completed"
    run["summary"] = "Demo complete: sample parsing, missing fields, duplicates, and unavailable-data handling were exercised. These are synthetic fixtures, not research findings."


async def inspect_live_candidates(run: dict, request: dict, raw_candidates: list[dict]) -> None:
    for raw in raw_candidates[:MAX_CANDIDATES]:
        started = time.monotonic()
        sample = None
        error_detail = "No public sample URL was supplied."
        original_url = valid_web_url(raw.get("url"))
        url = github_raw_sample_url(original_url)
        prepared = {**raw, "url": url}
        if url:
            run["usage"]["sample_fetches"] += 1
            try:
                sample = await asyncio.to_thread(fetch_public, url)
            except FetchError as error:
                error_detail = str(error)
        candidate = validate_candidate(prepared, request, sample, run.get("analysis_contract"))
        if url != original_url:
            candidate["download_resolution"] = {
                "kind": "github_raw_view", "original_url": original_url,
                "requested_url": url,
                "final_url": valid_web_url(sample.get("url")) if sample else "",
            }
            candidate["evidence"] = [{"label": "Original GitHub file preview", "url": original_url}] + candidate["evidence"][:5]
            candidate["checks"].insert(0, {
                "name": "Download URL", "status": "unknown",
                "detail": "Requested the raw view of the same GitHub CSV/JSON file. The original preview is retained in source evidence; this transport change is not evidence of data suitability.",
            })
            event(run, "sample", "Used the raw view of the same GitHub file; retained its original preview URL.")
        if sample is None:
            candidate["reason"] = error_detail
            candidate["limitations"].append("Sample could not be inspected; no rows were invented.")
        run["candidates"].append(candidate)
        event(run, "sample", "Public sample inspected." if sample else error_detail,
              status="ok" if sample else "partial", duration_ms=(time.monotonic() - started) * 1000)


_CURATED_RUN_ERRORS = {
    "The hosted audit stopped because its private result store became unavailable. No further audit calls were started.",
    'The hosted audit stopped or exceeded its time limit before completion. Partial observations are retained.',
    'The model API address is not configured correctly.',
    'The model API requires a credential-free HTTPS address.',
    'The model service is not configured.',
    'The model reasoning setting is not supported.',
    'The model service reached its rate or quota limit. Please try again later.',
    'The model service could not authenticate this server. The operator needs to check its configuration.',
    'The configured model is currently unavailable.',
    'The model service returned a redirect that was blocked to protect its credentials.',
    'The model service rejected the request. The operator needs to check model compatibility.',
    'The model service did not respond within the time limit.',
    'The model service could not be reached.',
    'The model service connection failed.',
    'The model response exceeded the allowed size.',
    'The model service returned an unreadable response.',

    "The four-minute run budget was reached. Partial observations are retained.",
    "Live mode requires Produck credentials and a configured model backend.",
    "The Produck router did not advertise both required tools.",
    "Research did not finish within the bounded model-step budget.",
    "Research did not return a candidate list.",
    "A successful discovery-and-execution sequence was not established; no live findings are claimed.",
    "MODEL_BASE_URL must be a credential-free HTTPS API base URL.",
    "The response could not be validated; no unsupported findings are claimed.",
    "A live service failed. Check credentials, connectivity, model compatibility, and the configured service status. Raw error details were withheld.",
}


def _markdown_text(value: object) -> str:
    """Render recorded prose literally, without creating HTML or Markdown links."""
    return re.sub(r"([\\`*_\[\]#])", r"\\\1", escape(text(value, None), quote=False))


def _markdown_link(label: object, value: object) -> str:
    url = valid_web_url(value)
    if not url:
        return _markdown_text(label) + " (no supported public source link recorded)"
    target = quote(url, safe=":/?#[]@!$&'*,;=+%~-._")
    return "[" + _markdown_text(label) + "](<" + target + ">)"


def report_markdown(run: dict) -> str:
    run = enrich_run(run)
    lines = ["# DatasetFit report", "", f"Mode: **{_markdown_text(run['mode'])}** | Status: **{_markdown_text(run['status'])}**", "", _markdown_text(run["question"]), "", _markdown_text(run["summary"]), ""]
    if run.get("error"):
        error = run["error"]
        public_error = error if isinstance(error, str) and error in _CURATED_RUN_ERRORS else "The run reported an error. Raw error details were withheld."
        lines += ["## Run error", "", _markdown_text(public_error), ""]
    lines += ["Next-step advice: " + run["next_steps_notice"], ""]
    if run.get("request"):
        lines += ["## Original brief", "", "```json", json.dumps(run["request"], indent=2, ensure_ascii=False), "```", ""]
    if run.get("analysis_contract"):
        lines += ["## Question interpreted before discovery", "", "AI-inferred requirements are hypotheses, not verified semantics. Review mappings and assumptions. Explicit user fields remain separate.", "", "```json", json.dumps(run["analysis_contract"], indent=2, ensure_ascii=False), "```", ""]
    for candidate in run["candidates"]:
        lines += [f"## {_markdown_text(candidate['name'])}", "", f"Fit: {_markdown_text(candidate['fit'])}. {_markdown_text(candidate['reason'])}", "", "Source: " + (_markdown_link("Recorded source", candidate['source_url']) if candidate['source_url'] else "Unknown"), "Data: " + (_markdown_link("Recorded data download", candidate['url']) if candidate['url'] else "Unknown"), f"Published license statement (not legal clearance): {_markdown_text(candidate['license'])}", ""]
        evidence = [item for item in bounded_list(candidate.get("evidence"), 6) if isinstance(item, dict)]
        if evidence:
            lines += ["### Source evidence", ""]
            for item in evidence:
                lines += ["- " + _markdown_link(item.get("label") or "Recorded source", item.get("url"))]
                notes = [item["note"]] if isinstance(item.get("note"), str) else []
                if isinstance(item.get("notes"), str):
                    notes.append(item["notes"])
                else:
                    notes.extend(note for note in bounded_list(item.get("notes"), 4) if isinstance(note, str))
                lines += ["  - Source note: " + _markdown_text(note) for note in notes if note.strip()]
            lines += [""]
        lines += [f"- {_markdown_text(check['name'])} [{_markdown_text(check['status'])}]: {_markdown_text(check['detail'])}" for check in candidate["checks"]]
        lines += ["", "Limitations:"] + [f"- {_markdown_text(item)}" for item in candidate["limitations"]] + [""]
        lines += ["### What can I do instead?", ""]
        for step in candidate["next_steps"]:
            choice = "Explicitly changes the question" if step["changes_question"] else "Preserves the original question"
            lines += [f"- **{_markdown_text(step['title'])}** ({choice}). {_markdown_text(step['reason'])} {_markdown_text(step['action'])}"]
            lines += [f"  - Recorded check: {_markdown_text(item['check'])} [{_markdown_text(item['status'])}]: {_markdown_text(item['detail'])}" for item in step["evidence"]]
        lines += [""]
    if run.get("service_receipts"):
        lines += ["## Verified service receipts", "", "```json", json.dumps(run["service_receipts"], indent=2), "```", ""]
    lines += ["## Usage", "", json.dumps(run["usage"], indent=2), "", "Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability."]
    return "\n".join(lines)


def make_loader(run: dict) -> str:
    selected = next((item for item in run["candidates"] if item["sample_rows"] and item["fit"] != "reject"), None)
    if not selected:
        raise ValueError("No suitable inspected sample is available for a loader.")
    if run["mode"] == "demo":
        return "# Synthetic DatasetFit demo fixture; no network request.\nimport json\nrows = " + repr(selected["sample_rows"]) + "\nprint(json.dumps(rows, indent=2))\n"
    fetch_code = Path(__file__).with_name("safe_fetch.py").read_text()
    parser_code = ("\n# Parser and limits are shared with DatasetFit's inspected sample checks.\n"
                   "import csv, io, json\n"
                   f"MAX_ROWS = {MAX_ROWS}\nMAX_COLUMNS = {MAX_COLUMNS}\n\n"
                   + inspect.getsource(text) + "\n" + inspect.getsource(parse_sample))
    entrypoint = ("\n# Selected source is data, never executable code.\nSOURCE_URL = " + repr(selected["url"])
                  + "\n# Refuse silent schema drift from the previously inspected sample.\nEXPECTED_COLUMNS = " + repr(selected.get("columns", []))
                  + "\n# This loader returns at most 200 rows, not the full dataset.\nORIGINAL_BRIEF = " + repr(run.get("request", {}))
                  + "\n\ndef load_sample():\n"
                    "    sample = fetch_public(SOURCE_URL)\n"
                    "    columns, rows = parse_sample(sample['body'], '', sample.get('truncated', False))\n"
                    "    missing = [name for name in EXPECTED_COLUMNS if name not in columns]\n"
                    "    if missing:\n"
                    "        raise FetchError('Source schema changed; previously observed columns are missing: ' + ', '.join(missing))\n"
                    "    return columns, rows\n"
                    "\nif __name__ == '__main__':\n"
                    "    columns, rows = load_sample()\n"
                    "    print(json.dumps(rows, indent=2))\n")
    return fetch_code + parser_code + entrypoint
