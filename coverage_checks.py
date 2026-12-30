"""Conservative temporal and geographic checks on an inspected table sample.

An observation at year/month precision describes an interval, not an invented
day. Missing sample overlap never establishes that the full dataset is unsuitable.
This module makes no network calls and does not infer geographic aliases.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime
import re
import unicodedata


_GRAIN_RANK = {"day": 0, "month": 1, "year": 2}
_DATE_NAMES = {
    "date", "year", "month", "time", "timestamp", "datetime", "period", "yearmonth",
    "year month", "calendar year", "observation date", "observed date", "observed at",
    "reference date", "report date", "reporting date", "period date", "time period",
    "start date", "end date", "start year", "end year",
}
_GEOGRAPHY_NAMES = {
    "country", "country name", "country code", "country iso2", "country iso3", "iso2", "iso3",
    "city", "city name", "state", "state name", "province", "province name", "district",
    "district name", "region", "region name", "location", "location name", "geography",
    "geographic area", "area name", "territory", "county", "municipality", "nation",
    "admin1", "admin2",
}


def _normalized(value: object) -> str:
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


def _column_name(value: object) -> str:
    return re.sub(r"[_\-/]+", " ", _normalized(value)).strip()


def _select_columns(columns: list[str], defaults: set[str], additional: object) -> list[str]:
    supplied = additional if isinstance(additional, list) else []
    names = defaults | {_column_name(value) for value in supplied if isinstance(value, str)}
    return list(dict.fromkeys(column for column in columns
                              if isinstance(column, str) and _column_name(column) in names))


def _temporal_interval(value: object) -> tuple[date, date, str] | None:
    if isinstance(value, datetime):
        day = value.date()
        return day, day, "day"
    if isinstance(value, date):
        return value, value, "day"
    if type(value) is int:
        if not 1 <= value <= 9999:
            return None
        value = f"{value:04d}"
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        if re.fullmatch(r"\d{4}", value):
            year = int(value)
            return date(year, 1, 1), date(year, 12, 31), "year"
        if re.fullmatch(r"\d{4}-\d{2}", value):
            year, month = map(int, value.split("-"))
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, 1), date(year, month, last_day), "month"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            day = date.fromisoformat(value)
            return day, day, "day"
        if re.match(r"^\d{4}-\d{2}-\d{2}[Tt ]", value):
            day = datetime.fromisoformat(value.replace("Z", "+00:00")).date()
            return day, day, "day"
    except (ValueError, OverflowError):
        return None
    return None


def _requested_grain(request: dict, contract: dict) -> tuple[str | None, str]:
    # The UI's default 'unspecified' means no explicit grain choice, so a
    # contract inferred from the question can still provide a reviewable one.
    requested = _normalized(request.get("time_grain"))
    explicit = requested in _GRAIN_RANK
    grain = requested if explicit else _normalized(contract.get("time_grain"))
    if grain not in _GRAIN_RANK:
        return None, ""
    return grain, "explicit" if explicit else "inferred from the analysis contract"


def _time_check(columns: list[str], rows: list[dict], request: dict, contract: dict) -> dict:
    chosen = _select_columns(columns, _DATE_NAMES, contract.get("date_columns"))
    by_row = []
    ambiguous_rows = 0
    for row in rows:
        intervals = [interval for column in chosen
                     if (interval := _temporal_interval(row.get(column))) is not None]
        if not intervals:
            by_row.append([])
            continue
        finest = min(intervals, key=lambda item: _GRAIN_RANK[item[2]])
        # Coarse derivative fields (such as year beside a full date) must
        # contain the finest interval, never broaden it. Different dates at
        # equal precision, or incompatible coarse fields, remain ambiguous.
        if any(low > finest[0] or high < finest[1] for low, high, _ in intervals):
            ambiguous_rows += 1
            by_row.append([])
        else:
            by_row.append([finest])
    observations = [interval for intervals in by_row for interval in intervals]
    valid_rows = sum(bool(intervals) for intervals in by_row)
    grains = {interval[2] for interval in observations}
    grain, origin = _requested_grain(request, contract)
    grain_detail = f" Requested temporal grain: {grain} ({origin})." if grain else ""
    if observations:
        observed = (f" Observed temporal grain: {', '.join(sorted(grains, key=_GRAIN_RANK.get))}."
                    f" Sample time intervals span {min(item[0] for item in observations).isoformat()}"
                    f" to {max(item[1] for item in observations).isoformat()}"
                    f" in {valid_rows} of {len(rows)} rows using {', '.join(chosen)}.")
    elif ambiguous_rows:
        observed = " No unambiguous temporal observations remained for coverage checks."
    else:
        observed = " No valid ISO day/timestamp, YYYY-MM month, or YYYY year values were observed in recognized time columns."
    if ambiguous_rows:
        observed += (f" {ambiguous_rows} rows contain conflicting time columns and were excluded"
                     " from overlap and grain checks; possible start/end interval semantics were not inferred.")
    start_value, end_value = request.get("start_date"), request.get("end_date")
    has_start, has_end = start_value not in (None, ""), end_value not in (None, "")
    if not has_start and not has_end and grain is None:
        return {"name": "Requested time coverage", "status": "unknown",
                "detail": "No requested time constraint." + observed}
    start_interval = _temporal_interval(start_value) if has_start else None
    end_interval = _temporal_interval(end_value) if has_end else None
    if (has_start and start_interval is None) or (has_end and end_interval is None):
        return {"name": "Requested time coverage", "status": "unknown",
                "detail": "The requested date boundary could not be interpreted safely." + grain_detail + observed}
    start = start_interval[0] if start_interval else date.min
    end = end_interval[1] if end_interval else date.max
    if start > end:
        return {"name": "Requested time coverage", "status": "unknown",
                "detail": "The requested start date is after the end date." + grain_detail + observed}
    if not observations:
        return {"name": "Requested time coverage", "status": "unknown",
                "detail": "Requested time coverage remains unknown." + grain_detail + observed}
    coarser = grain is not None and any(_GRAIN_RANK[item] > _GRAIN_RANK[grain] for item in grains)
    if has_start or has_end:
        matches = sum(any(low <= end and high >= start for low, high, _ in intervals) for intervals in by_row)
        range_label = f"{start.isoformat() if has_start else 'an open start'} to {end.isoformat() if has_end else 'an open end'}"
        detail = f"{matches} of {valid_rows} rows with unambiguous time values have interval overlap with {range_label}."
        status = "unknown" if not matches else "partial" if coarser or valid_rows < len(rows) else "pass"
        if not matches:
            detail += " This bounded sample may omit later or other records; non-overlap does not reject the full dataset."
    else:
        detail = "No date range was requested; this check compares temporal grain only."
        status = "partial" if coarser or valid_rows < len(rows) else "pass"
    if coarser:
        detail += " Some observations are coarser than the requested grain; finer coverage has not been established."
    detail += grain_detail + observed + " These observations do not establish full dataset coverage."
    return {"name": "Requested time coverage", "status": status, "detail": detail}


def _geography_check(columns: list[str], rows: list[dict], request: dict, contract: dict) -> dict:
    region = _normalized(request.get("region"))
    if not region:
        return {"name": "Requested geography", "status": "unknown", "detail": "No requested geographic constraint."}
    chosen = _select_columns(columns, _GEOGRAPHY_NAMES, contract.get("geography_columns"))
    if not chosen:
        return {"name": "Requested geography", "status": "unknown",
                "detail": "No recognized geographic columns were available; occurrences in arbitrary text do not establish geographic coverage."}
    matches = sum(any(_normalized(row.get(column)) == region for column in chosen) for row in rows)
    if matches:
        return {"name": "Requested geography", "status": "partial",
                "detail": f"Exact normalized region text appears in {matches} of {len(rows)} sample rows in {', '.join(chosen)}. Text presence does not establish geographic identity, completeness, or full dataset coverage."}
    return {"name": "Requested geography", "status": "unknown",
            "detail": f"No exact normalized region match was observed in {', '.join(chosen)}. This bounded sample may omit relevant places; absence does not reject the full dataset. Geographic aliases and substrings were not inferred."}


def coverage_checks(columns: list[str], rows: list[dict], request: dict,
                    contract: dict | None = None) -> list[dict]:
    """Return time and geography checks with name/status/detail strings only.

    Optional contract fields: time_grain, date_columns, geography_columns.
    Only existing named columns are inspected. A check may be pass, partial, or
    unknown; sample-only time/geographic absence never returns reject.
    """
    contract = contract if isinstance(contract, dict) else {}
    cleaned_rows = [row if isinstance(row, dict) else {} for row in rows]
    return [_time_check(columns, cleaned_rows, request, contract),
            _geography_check(columns, cleaned_rows, request, contract)]
