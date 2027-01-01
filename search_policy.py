"""Build bounded catalog lookups from data, never model-authored JavaScript."""
from __future__ import annotations

import json
import re


class SearchPolicyError(ValueError):
    pass


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise SearchPolicyError("Search arguments must not contain duplicate fields.")
        result[key] = value
    return result


def _bounded_text(value, limit):
    return (isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())
            and not any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in value))


def _emit(code):
    if len(code) > 10_000:
        raise SearchPolicyError("The encoded catalog query exceeded its size limit.")
    return code


def parse_api_search(arguments: object) -> str:
    """Accept one query or route lookup and emit one JSON-quoted router call."""
    if not isinstance(arguments, str) or not 1 <= len(arguments) <= 4096:
        raise SearchPolicyError("Search requires one bounded JSON object.")
    try:
        proposal = json.loads(arguments, object_pairs_hook=_pairs,
                              parse_constant=lambda value: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError):
        raise SearchPolicyError("Search requires strict JSON without duplicate fields.") from None
    if not isinstance(proposal, dict):
        raise SearchPolicyError("Search arguments must be a JSON object.")
    if "route_id" in proposal:
        route = proposal["route_id"]
        if (set(proposal) != {"route_id"} or not _bounded_text(route, 240)
                or not re.fullmatch(r"[a-z0-9_-]+:(?:get|post):/[^\s]{0,200}", route)):
            raise SearchPolicyError("A route lookup accepts only one valid route_id.")
        return _emit("async () => await produck.getRoute(" + json.dumps(route, ensure_ascii=True) + ")")
    if set(proposal) - {"query", "provider", "limit"} or not _bounded_text(proposal.get("query"), 1000):
        raise SearchPolicyError("Search requires a query and optional provider and limit; do not supply code.")
    limit = proposal.get("limit", 3)
    if type(limit) is not int or not 1 <= limit <= 5:
        raise SearchPolicyError("Search limit must be an integer from one to five.")
    options = {"limit": limit}
    if "provider" in proposal:
        provider = proposal["provider"]
        if not isinstance(provider, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", provider):
            raise SearchPolicyError("Use an exact provider ID from discovery.")
        options["provider"] = provider
    return _emit("async () => await produck.search(" + json.dumps(proposal["query"], ensure_ascii=True)
                 + ", " + json.dumps(options, ensure_ascii=True) + ")")


def api_search_tool(router_tool: dict) -> dict:
    return {"type": "function", "function": {
        "name": "search",
        "description": (
            "Discover Produck API services/routes by capability, not dataset content. "
            "Pass {query, optional provider, optional limit} for catalog search; provider must be "
            "an exact discovered provider ID. Or pass only {route_id} to inspect one discovered route. "
            "Do not supply JavaScript or a code field. The app constructs the actual Produck search call. "
            "The following original router description is transport reference; this structured argument schema takes precedence:\n"
            + router_tool["function"].get("description", "")
        ),
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "maxLength": 1000,
                      "description": "Catalog capability query, such as search public web pages or scrape a public webpage."},
            "provider": {"type": "string", "maxLength": 80,
                         "description": "Optional exact provider ID returned by catalog discovery."},
            "limit": {"type": "integer", "minimum": 1, "maximum": 5,
                      "description": "Maximum catalog results; defaults to 3."},
            "route_id": {"type": "string", "maxLength": 240,
                         "description": "Alternative to query: inspect this exact discovered route. Do not include other fields."},
        }, "additionalProperties": False}
    }}
