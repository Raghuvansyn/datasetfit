"""Redacted evidence from the observed Produck MCP response contract.

Security boundary: execute.structuredContent.result is JS-returned data, not
an independent audit log. Only verify_controlled_call may assert provider
success, and ONLY when the caller constructed a fixed produck.call wrapper.
Never invoke it to validate arbitrary model-authored JavaScript or claims.
"""
from __future__ import annotations

from collections.abc import Mapping
import math
import re

_ROUTE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]{0,79}):(get|post|put|patch|delete|head|options):(/[A-Za-z0-9_./{}:@%+\-]*)$", re.I)


def _mapping(value: object) -> dict:
    if isinstance(value, Mapping):
        return dict(value)
    if hasattr(value, "model_dump"):
        result = value.model_dump(by_alias=True)
        return dict(result) if isinstance(result, Mapping) else {}
    return {}


def _route(value: object) -> tuple[str, str] | None:
    if not isinstance(value, str) or len(value) > 700:
        return None
    match = _ROUTE.fullmatch(value)
    return (value, match.group(1)) if match else None


def _duration(value: object) -> int | float | None:
    if type(value) in {int, float} and math.isfinite(value) and value >= 0:
        return value
    return None


def _envelope(mcp_result: object) -> tuple[dict, dict, bool | None]:
    outer = _mapping(mcp_result)
    structured = outer.get("structuredContent")
    if not isinstance(structured, dict):
        return outer, {}, False if outer.get("isError") is True else None
    if outer.get("isError") is True or structured.get("error") is not None:
        return outer, structured, False
    succeeded = True if outer.get("isError") is False and "error" in structured else None
    return outer, structured, succeeded


def _call_observation(value: object) -> dict | None:
    if not isinstance(value, dict) or not (route := _route(value.get("route_id"))):
        return None
    status = value.get("status")
    if type(status) is not int or not 100 <= status <= 599:
        return None
    return {"route_id": route[0], "provider_id": route[1], "http_status": status,
            "duration_ms": _duration(value.get("latency_ms")),
            "body_truncated": value.get("body_truncated") if type(value.get("body_truncated")) is bool else None}


def summarize_router_result(tool_name: str, mcp_result: object) -> dict:
    """Metadata only; discovery/results alone never verify provider execution."""
    _, structured, succeeded = _envelope(mcp_result)
    discovered = {}
    observed = []
    pending = [(structured.get("result"), 0)]
    visited = 0
    while pending and visited < 1000:
        value, depth = pending.pop()
        visited += 1
        if depth > 8:
            continue
        if isinstance(value, dict):
            observation = _call_observation(value)
            if observation:
                observed.append(observation)
                # Provider bodies/headers are neither inspected nor exported.
                continue
            if tool_name == "search":
                route = _route(value.get("routeId"))
                if route and value.get("providerId") == route[1]:
                    discovered[route[0]] = {"route_id": route[0], "provider_id": route[1]}
            pending.extend((item, depth + 1) for key, item in value.items()
                           if key not in {"body", "headers", "content", "logs", "code"})
        elif isinstance(value, list):
            pending.extend((item, depth + 1) for item in value[:100])
    return {"router_tool": tool_name if tool_name in {"search", "execute"} else "unknown",
            "router_succeeded": succeeded,
            "duration_ms": _duration(structured.get("latency_ms")),
            "discovered_routes": sorted(discovered.values(), key=lambda item: item["route_id"]),
            "observed_route_responses": observed[:32],
            "verified_providers": [], "multi_service_verified": None,
            "evidence_limitation": "Discovery and arbitrary JS-returned results do not independently verify provider execution. Historical verified2xxCount and console logs are not counted."}


def verify_controlled_call(mcp_result: object, expected_route_id: str) -> dict:
    """Verify one application-owned fixed `return await produck.call({...})`.

    expected_route_id must come from the application-validated request, never
    from returned/model-authored content. This function cannot itself prove
    that its caller executed the required fixed wrapper.
    """
    _, structured, router_success = _envelope(mcp_result)
    expected = _route(expected_route_id)
    actual = structured.get("result")
    observation = _call_observation(actual)
    out = {"route_id": expected[0] if expected else None,
           "provider_id": expected[1] if expected else None,
           "http_status": observation["http_status"] if observation else None,
           "duration_ms": observation["duration_ms"] if observation else None,
           "router_succeeded": router_success, "succeeded": False,
           "evidence_source": "application_controlled_router_call"}
    required = {"route_id", "status", "headers", "body", "body_truncated", "latency_ms"}
    if expected is None:
        out["reason"] = "The application supplied an invalid route identifier."
    elif router_success is not True:
        out["reason"] = "The MCP/router envelope did not establish successful execution."
    elif not isinstance(actual, dict) or not required.issubset(actual) or observation is None:
        out["reason"] = "The returned data did not match the observed direct route-call receipt."
    elif actual["route_id"] != expected_route_id:
        out["reason"] = "The returned route did not match the application-requested route."
    elif not 200 <= observation["http_status"] < 300:
        out["reason"] = "The provider returned a non-success HTTP status."
    else:
        out["succeeded"] = True
        out["reason"] = "The fixed application call returned a matching route and a successful HTTP status."
    return out


def verified_provider_summary(controlled_call_evidence: list[dict]) -> dict:
    """Combine only evidence produced by verify_controlled_call in this run."""
    providers = sorted({item["provider_id"] for item in controlled_call_evidence
                        if item.get("succeeded") is True
                        and item.get("evidence_source") == "application_controlled_router_call"
                        and isinstance(item.get("provider_id"), str)})
    return {"verified_providers": providers, "verified_provider_count": len(providers),
            "multi_service_verified": len(providers) >= 2}
