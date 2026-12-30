"""Deterministic advice from recorded checks; never performs a repair or call."""
from __future__ import annotations

from copy import deepcopy
import re

NEXT_STEPS_VERSION = 1
NEXT_STEPS_NOTICE = (
    "Suggested next steps are advice derived from recorded checks, not new findings. "
    "No new inspection or service call was made to produce them. The original brief "
    "is unchanged; any proposed change to the question requires your choice."
)
_STATUSES = {"pass", "partial", "reject", "unknown"}
_CHECKS = {"Parseable sample", "Required columns", "Question requirements", "Missing values",
           "Duplicate rows", "Requested time coverage", "Requested geography"}


def _excerpt(value: str, limit: int = 800) -> str:
    # Advice never imports source URLs, raw provider errors, or account fields.
    # Redact credential-shaped text even if it entered a recorded check label.
    value = re.sub(r"https?://[^\s)\]]+", "[recorded URL omitted]", value, flags=re.I)
    value = re.sub(r"\bBearer\s+\S+|\bsk-[A-Za-z0-9_-]{8,}", "[redacted]", value, flags=re.I)
    value = re.sub(r"\b(api[_ -]?key|token|password|secret)\s*[:=]\s*[^\s,;]+", r"\1=[redacted]", value, flags=re.I)
    return value[:limit]


def _recorded_checks(candidate: dict) -> list[dict]:
    raw = candidate.get("checks")
    if not isinstance(raw, list):
        return []
    checks = []
    for item in raw[:40]:
        if not isinstance(item, dict):
            continue
        name, status, detail = item.get("name"), item.get("status"), item.get("detail")
        if (isinstance(name, str) and (name in _CHECKS or name.startswith("Question requirement: "))
                and isinstance(status, str) and status in _STATUSES and isinstance(detail, str)):
            checks.append({"check": _excerpt(name, 160), "status": status, "detail": _excerpt(detail)})
    return checks


def candidate_next_steps(candidate: dict) -> list[dict]:
    """Suggest at most four manual next steps without changing evidence or goals."""
    checks = _recorded_checks(candidate)
    by_name = {item["check"]: item for item in checks}
    steps = []

    def add(identifier, title, reason, action, evidence, changes_question=False):
        if len(steps) < 4:
            steps.append({"id": identifier, "title": title, "reason": reason, "action": action,
                          "evidence": deepcopy(evidence[:3]), "changes_question": changes_question})

    parse = by_name.get("Parseable sample")
    uninspected = parse is None and not candidate.get("sample_rows")
    if uninspected or parse and parse["status"] != "pass":
        add("inspect-download", "Find an inspectable download",
            "A usable sample has not been established in the recorded results.",
            "Follow the recorded source page to locate a direct public CSV or flat JSON download, "
            "or request a bounded export. Confirm its format and access, then inspect it in a new audit. "
            "No replacement URL or successful download is assumed.", [parse] if parse else [])
        return steps

    explicit = by_name.get("Required columns")
    inferred = [item for item in checks if item["check"].startswith("Question requirement: ")
                and item["status"] != "pass"]
    if explicit and explicit["status"] == "reject":
        add("verify-required-fields", "Find data for the required fields",
            "The recorded sample does not satisfy all explicitly required columns.",
            "Check permitted sources and their dictionaries for the required concepts and documented header mappings. "
            "Keep the explicit requirements and source restrictions. If permitted sources cannot supply the fields, "
            "report that limitation. Changing the permitted source or dataset requires your explicit choice; "
            "any mapping needs your review before a new audit.", [explicit] + inferred)
    elif inferred or (by_name.get("Question requirements") or {}).get("status") == "unknown":
        add("review-question-mapping", "Review the question-to-column mapping",
            "One or more proposed requirements remain unsupported or unverified.",
            "Review the original question, proposed concepts, column meanings, and expected types against "
            "the dictionaries of permitted sources. Correct a mistaken inferred mapping explicitly while preserving "
            "required fields and source restrictions. If permitted sources cannot support the requirement, report "
            "that limitation. Changing the permitted source or dataset requires your explicit choice.",
            inferred or [by_name["Question requirements"]])

    temporal = by_name.get("Requested time coverage")
    time_detail = temporal["detail"] if temporal else ""
    if temporal and "coarser than the requested grain" in time_detail:
        match = re.search(r"Requested temporal grain: (day|month|year)\b", time_detail)
        resolution = {"day": "daily", "month": "monthly", "year": "yearly"}.get(match.group(1), "requested") if match else "requested"
        add("preserve-time-goal", "Keep the " + resolution + " question",
            "The recorded time check has not established the finer resolution the question needs.",
            "Preserve the original question and source restrictions. Check whether permitted sources provide "
            "observations at the requested resolution; if they do not, report that limitation. Changing the "
            "permitted source or dataset requires your explicit choice. Verify timestamp definitions and actual "
            "sampling frequency; interpolation would not create newly observed measurements.", [temporal])
        add("compare-observation-times", "Consider comparisons at documented observation times",
            "A different question may be possible if you choose to use the source's documented observation times.",
            "First confirm the actual observation times and sampling frequency from source documentation. "
            "If useful for your purpose, explicitly revise the brief to compare those observations and run a new audit. "
            "Year precision alone does not establish annual sampling or any regular interval.", [temporal], True)

    coverage = [item for item in checks if item["check"] in {"Requested time coverage", "Requested geography"}
                and item["status"] in {"unknown", "reject"}
                and not item["detail"].startswith(("No requested time constraint.", "No requested geographic constraint."))]
    if coverage:
        add("inspect-representative-sample", "Inspect a sample focused on the requested dates and places",
            "The recorded checks do not establish the requested time or geographic coverage.",
            "Verify the time and geographic column definitions, then obtain a filtered or representative sample "
            "for the requested dates and places and inspect it. Missing matches in a bounded sample do not rule "
            "out the complete dataset; do not change the requested coverage silently.", coverage)

    quality = [item for item in checks if item["check"] in {"Missing values", "Duplicate rows"}
               and item["status"] in {"partial", "reject"}]
    if quality:
        add("investigate-missing-duplicates", "Investigate missing cells and repeated rows",
            "The recorded sample contains missing cells or repeated rows that need interpretation.",
            "Check the source's observation unit, identifiers, missing-value definitions, and extraction process. "
            "Establish the cause before choosing a cleaning rule; do not automatically drop duplicates or impute "
            "missing values. Validate any chosen transformation separately.", quality)

    if not steps:
        add("verify-source-context", "Verify units, provenance, and complete coverage",
            "Passing sample checks do not establish complete analytical suitability.",
            "Review documented units and definitions, source provenance and licensing, and coverage beyond the "
            "bounded sample. Confirm that the observations support the intended comparison or prediction before "
            "building on them. No full-dataset verification has been performed by this advice.",
            [item for item in checks if item["check"] in {"Parseable sample", "Required columns", "Requested time coverage"}])
    return steps


def enrich_run(run: dict) -> dict:
    """Return advice on a deep copy, including for historical saved replays."""
    response = deepcopy(run)
    response["next_steps_version"] = NEXT_STEPS_VERSION
    response["next_steps_notice"] = NEXT_STEPS_NOTICE
    candidates = response.get("candidates")
    if isinstance(candidates, list):
        for candidate in candidates:
            if isinstance(candidate, dict):
                candidate["next_steps"] = candidate_next_steps(candidate)
    return response
