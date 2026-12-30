"""Bounded, model-inferred question requirements and sample-only checks.

The contract is data, never code. These checks establish column/value evidence
for an inferred mapping; they do not establish that the model understood the
question or that a complete dataset is suitable for the analysis.
"""
from __future__ import annotations

from datetime import datetime
import math
import re


_KINDS = {"number", "text", "date", "any"}
_GRAINS = {"day", "month", "year", "unspecified"}
_TOP_KEYS = {"fields", "time_grain", "date_columns", "geography_columns", "notes", "source"}
_UNKNOWN = {
    "name": "Question requirements", "status": "unknown",
    "detail": "No explicit analyzable question contract is available. Parseability alone does not prove relevance to the question.",
}


def _string(value: object, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("The question contract contains an invalid or oversized text field.")
    return value.strip()


def _strings(value: object, maximum: int, *, minimum: int = 0, length: int = 120) -> list[str]:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ValueError("The question contract contains an invalid or oversized list.")
    return list(dict.fromkeys(_string(item, length) for item in value))


def _column_key(value: str) -> str:
    return re.sub(r"[\s_-]+", "", value.casefold())


def normalize_contract(raw: object) -> dict:
    """Validate untrusted JSON-shaped requirements without inferring new ones."""
    if not isinstance(raw, dict) or set(raw) - _TOP_KEYS:
        raise ValueError("The question contract has an unsupported structure.")
    if raw.get("source", "model_inferred") != "model_inferred":
        raise ValueError("Question contracts must be labeled model-inferred.")
    fields = raw.get("fields")
    if not isinstance(fields, list) or not 1 <= len(fields) <= 12:
        raise ValueError("The question contract requires one to twelve analyzable fields.")
    normalized = []
    seen = set()
    for field in fields:
        if not isinstance(field, dict) or set(field) != {"concept", "columns", "kind"}:
            raise ValueError("Each question field requires a concept, column aliases, and kind.")
        concept = _string(field["concept"], 120)
        aliases = _strings(field["columns"], 8, minimum=1)
        kind = field["kind"]
        if not isinstance(kind, str) or kind not in _KINDS:
            raise ValueError("The question contract contains an unsupported field kind.")
        if concept.casefold() in seen or any(not _column_key(alias) for alias in aliases):
            raise ValueError("The question contract contains duplicate concepts or unusable aliases.")
        seen.add(concept.casefold())
        normalized.append({"concept": concept, "columns": aliases, "kind": kind})
    grain = raw.get("time_grain", "unspecified")
    if not isinstance(grain, str) or grain not in _GRAINS:
        raise ValueError("The question contract contains an unsupported time grain.")
    return {
        "source": "model_inferred", "fields": normalized, "time_grain": grain,
        "date_columns": _strings(raw.get("date_columns", []), 8),
        "geography_columns": _strings(raw.get("geography_columns", []), 8),
        "notes": _strings(raw.get("notes", []), 4, length=250),
    }


def _empty(value: object) -> bool:
    return value is None or isinstance(value, str) and not value.strip()


def _number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (ValueError, TypeError, OverflowError):
        return False


def _date(value: object) -> bool:
    if not isinstance(value, str):
        return False
    value = value.strip()
    if re.fullmatch(r"[0-9]{4}", value):
        return 1 <= int(value) <= 9999
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        value += "-01"
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ].+)?", value):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def check_contract(columns: list[str], rows: list[dict], contract: object) -> list[dict]:
    """Check model-inferred mappings against an inspected sample only.

    Explicit user-required columns are deliberately outside this function and
    must retain their own checks. No supplied rows or requirements are mutated.
    """
    demo = isinstance(contract, dict) and contract.get("source") == "demo_fixture"
    if demo:
        contract = {key: value for key, value in contract.items() if key != "source"}
    try:
        contract = normalize_contract(contract)
    except ValueError:
        return [dict(_UNKNOWN)]
    observed = {}
    for column in columns:
        if isinstance(column, str):
            observed.setdefault(_column_key(column), []).append(column)
    checks = []
    for field in contract["fields"]:
        check = {"name": "Question requirement: " + field["concept"], "status": "unknown", "detail": ""}
        matches = list(dict.fromkeys(column for alias in field["columns"]
                                    for column in observed.get(_column_key(alias), [])))
        prefix = ("Synthetic demo mapping for " if demo else "Model-inferred mapping for ") + field["concept"] + ": "
        if not matches:
            check.update(status="reject", detail=prefix + "no column matched the proposed aliases ("
                         + ", ".join(field["columns"]) + ") in the inspected sample. This does not prove absence from the complete dataset.")
        elif len(matches) > 1:
            check["detail"] = prefix + "multiple observed columns match (" + ", ".join(matches) + "); the mapping is ambiguous and needs review."
        else:
            column = matches[0]
            values = [row.get(column) for row in rows]
            nonempty = [value for value in values if not _empty(value)]
            prefix += "observed column " + column + ". "
            if not nonempty:
                check["detail"] = prefix + "No nonempty sample values were observed; the inferred requirement remains unverified."
            elif field["kind"] in {"number", "date"}:
                valid = sum((_number if field["kind"] == "number" else _date)(value) for value in nonempty)
                check["status"] = "pass" if valid == len(nonempty) else "partial" if valid else "reject"
                description = "finite numeric values" if field["kind"] == "number" else "parseable ISO date, month, or year values"
                check["detail"] = prefix + f"{valid} of {len(nonempty)} nonempty sample values are {description}. "
                check["detail"] += "This does not verify units, meaning, or analytical suitability." if field["kind"] == "number" else "This checks value format, not requested time coverage or granularity."
            else:
                check["status"] = "pass"
                check["detail"] = prefix + f"{len(nonempty)} nonempty sample values were observed. Their semantic meaning and analytical suitability remain unverified."
        checks.append(check)
    return checks
