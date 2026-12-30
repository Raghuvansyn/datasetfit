"""Construct one bounded read-only router call from a JSON-only proposal."""
from __future__ import annotations

import json
import re

from safe_fetch import FetchError, public_target

VETTED_POSTS = {"exa:post:/search", "firecrawl:post:/scrape"}


class RoutePolicyError(ValueError):
    pass


def _pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise RoutePolicyError("Duplicate fields are not permitted.")
        result[key] = value
    return result


def parse_call(code: object) -> dict:
    if not isinstance(code, str) or len(code) > 10_000:
        raise RoutePolicyError("Provide one bounded controlled call.")
    match = re.fullmatch(r"\s*async\s*\(\s*\)\s*=>\s*await\s+produck\.call\((\{.*\})\)\s*", code, re.DOTALL)
    if not match:
        raise RoutePolicyError('Execute must be exactly async () => await produck.call(<JSON object>), with no other JavaScript.')
    try:
        call = json.loads(match.group(1), object_pairs_hook=_pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError):
        raise RoutePolicyError("The controlled call must contain strict JSON only.") from None
    if not isinstance(call, dict) or set(call) - {"route_id", "path_params", "query", "body"}:
        raise RoutePolicyError("Only route_id, path_params, query, and body are accepted; credentials and headers are forbidden.")
    route = call.get("route_id")
    if not isinstance(route, str) or not re.fullmatch(r"[a-z0-9_-]+:(?:get|post):/[^\s]{1,200}|[a-z0-9_-]+:(?:get|post):/", route):
        raise RoutePolicyError("A valid discovered public GET or vetted POST route_id is required.")
    for field in ("path_params", "query", "body"):
        if field in call and not isinstance(call[field], dict):
            raise RoutePolicyError("Call parameters must be JSON objects.")
    return call


def route_from_lookup(result: object, expected: str) -> dict:
    if hasattr(result, "model_dump"):
        result = result.model_dump(by_alias=True)
    if not isinstance(result, dict) or result.get("isError") is not False:
        raise RoutePolicyError("The route metadata lookup did not succeed.")
    envelope = result.get("structuredContent")
    route = envelope.get("result") if isinstance(envelope, dict) and envelope.get("error") is None else None
    if not isinstance(route, dict) or route.get("routeId") != expected:
        raise RoutePolicyError("The router did not return the requested route metadata.")
    return route


def _public_urls(value, *, depth=0):
    if depth > 5:
        raise RoutePolicyError("Parameters are nested too deeply.")
    if isinstance(value, dict):
        if len(value) > 30:
            raise RoutePolicyError("Too many request parameters.")
        for key, item in value.items():
            if re.search(r"(?:authorization|password|secret|token|api.?key|headers|webhook|callback|actions)", key, re.I):
                raise RoutePolicyError("Credentials, callbacks, browser actions, and headers are not allowed.")
            _public_urls(item, depth=depth + 1)
    elif isinstance(value, list):
        if len(value) > 10:
            raise RoutePolicyError("Parameter lists are limited to ten values.")
        for item in value:
            _public_urls(item, depth=depth + 1)
    elif isinstance(value, str):
        if len(value) > 2500:
            raise RoutePolicyError("A request parameter exceeded its size limit.")
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value):
            try:
                public_target(value)
            except FetchError:
                raise RoutePolicyError("A requested URL is not a validated public HTTP(S) target.") from None


def canonical_call(call: dict, route: dict) -> str:
    route_id = call["route_id"]
    method = route.get("method")
    public_get = method == "GET" and route_id.split(":", 2)[1] == "get" and route.get("auth_policy") == "public" and route.get("auth_status") == "public"
    vetted_post = method == "POST" and route_id in VETTED_POSTS and route.get("auth_status") in {"public", "instant", "ready"} and route.get("auth_policy") in {"public", "instant"}
    if route.get("routeId") != route_id or not (public_get or vetted_post):
        raise RoutePolicyError("Only discovered public GET routes or vetted public-data search/scrape routes are allowed.")
    if public_get and "body" in call:
        raise RoutePolicyError("GET routes do not accept a request body in this app.")
    if vetted_post and (call.get("query") or call.get("path_params")):
        raise RoutePolicyError("Vetted search/scrape routes accept body parameters only.")
    body = call.get("body", {})
    if route_id == "exa:post:/search":
        if set(body) - {"query", "numResults", "type", "includeDomains", "excludeDomains", "contents"}:
            raise RoutePolicyError("Exa search accepts only bounded query, result, domain, type, and content options.")
        if not isinstance(body.get("query"), str) or not 1 <= len(body["query"]) <= 2000:
            raise RoutePolicyError("Exa requires a bounded public-data search query.")
        if type(body.get("numResults", 3)) is not int or not 1 <= body.get("numResults", 3) <= 5:
            raise RoutePolicyError("Search is limited to five results.")
        if body.get("type", "auto") not in {"auto", "lite", "fast"}:
            raise RoutePolicyError("Only standard bounded search modes are allowed.")
    if route_id == "firecrawl:post:/scrape":
        if set(body) - {"url", "formats", "onlyMainContent"} or not isinstance(body.get("url"), str):
            raise RoutePolicyError("Scrape accepts a public URL, markdown/text formats, and onlyMainContent only.")
        if body.get("formats", ["markdown"]) not in (["markdown"], ["text"]):
            raise RoutePolicyError("Scrape is limited to one text or markdown format.")
        if "onlyMainContent" in body and type(body["onlyMainContent"]) is not bool:
            raise RoutePolicyError("onlyMainContent must be boolean.")
        try:
            public_target(body["url"])
        except FetchError:
            raise RoutePolicyError("Scrape requires a validated public HTTP(S) target.") from None
        call = {**call, "body": {**body, "formats": body.get("formats", ["markdown"]), "onlyMainContent": body.get("onlyMainContent", True)}}
    _public_urls(call)
    return "async () => await produck.call(" + json.dumps(call, ensure_ascii=True, separators=(",", ":")) + ")"
