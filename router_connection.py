"""Bounded MCP startup recovery. No operation after the yield is retried.

The caller retains its overall audit timeout and tool/model budgets. The one
retry here only repeats connection and read-only tools/list, never call_tool.
SDK imports are lazy so the boundary can be tested without provider access.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import errno
import socket
import ssl
import time
from urllib.error import HTTPError, URLError


_MESSAGES = {
    "router_auth_failed": "Produck rejected the configured credentials. Check the router key before starting another audit.",
    "router_rate_limited": "Produck is rate limited. No router tool ran during setup; try again later.",
    "router_unavailable": "Produck is temporarily unavailable during setup. No router tool ran during setup.",
    "router_timeout": "Produck setup timed out. No router tool ran during setup.",
    "router_network_error": "Produck could not be reached during setup. No router tool ran during setup.",
    "router_request_rejected": "Produck rejected the setup request. Check the configured router endpoint and access.",
    "router_schema_invalid": "Produck did not provide valid search and execute tool definitions. No router tool ran during setup.",
    "router_connection_failed": "Produck setup failed before any router tool ran. Check the connection and router configuration.",
}


class RouterSetupError(Exception):
    """Safe structured failure; raw SDK messages are never used as public text."""

    def __init__(self, code: str, *, retryable: bool = False, provider_status: int | None = None):
        self.code = code if code in _MESSAGES else "router_connection_failed"
        self.public_message = _MESSAGES[self.code]
        self.retryable = retryable is True
        self.provider_status = provider_status if type(provider_status) is int and 100 <= provider_status <= 599 else None
        super().__init__(self.public_message)


def _status(error: Exception) -> int | None:
    if isinstance(error, HTTPError):
        status = error.code
    else:
        status = getattr(error, "status_code", None)
        if status is None:
            status = getattr(getattr(error, "response", None), "status_code", None)
    return status if type(status) is int and 100 <= status <= 599 else None


def _single_failure(error: Exception) -> RouterSetupError:
    if isinstance(error, RouterSetupError):
        return error
    # A policy/schema/programming error is not made retryable by an incidental
    # status_code attribute or by a transient exception in its context chain.
    if isinstance(error, (ValueError, TypeError, PermissionError, ssl.SSLError)):
        return RouterSetupError("router_connection_failed")
    status = _status(error)
    if status in {401, 403}:
        return RouterSetupError("router_auth_failed", provider_status=status)
    if status == 429:
        return RouterSetupError("router_rate_limited", provider_status=status)
    if status is not None:
        return RouterSetupError("router_unavailable" if status >= 500 else "router_request_rejected",
                                retryable=status >= 500, provider_status=status)
    if isinstance(error, TimeoutError):
        return RouterSetupError("router_timeout", retryable=True)
    if isinstance(error, URLError):
        return _single_failure(error.reason) if isinstance(error.reason, Exception) else RouterSetupError("router_connection_failed")
    if isinstance(error, socket.gaierror):
        return RouterSetupError("router_network_error", retryable=error.errno == socket.EAI_AGAIN)
    network_errno = {errno.ECONNABORTED, errno.ECONNREFUSED, errno.ECONNRESET,
                     errno.EHOSTUNREACH, errno.ENETUNREACH, errno.EPIPE, errno.ETIMEDOUT}
    if isinstance(error, ConnectionError) or (isinstance(error, OSError) and error.errno in network_errno):
        return RouterSetupError("router_network_error", retryable=True)
    # httpx2 is used by the installed MCP SDK; support its upstream module names
    # too, without eagerly importing either client. Match types, never messages.
    timeout_types = {"TimeoutException", "ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout"}
    network_types = {"NetworkError", "ConnectError", "ReadError", "WriteError", "CloseError", "RemoteProtocolError"}
    for kind in type(error).__mro__:
        if kind.__module__.split(".")[0] not in {"httpx", "httpx2", "httpcore", "httpcore2"}:
            continue
        if kind.__name__ in timeout_types:
            return RouterSetupError("router_timeout", retryable=True)
        if kind.__name__ in network_types:
            return RouterSetupError("router_network_error", retryable=True)
    return RouterSetupError("router_connection_failed")


def _failure(error: Exception) -> RouterSetupError:
    """Retry groups only when every leaf/context is a known transient failure.

    Contexts matter because a cleanup timeout must not hide an authentication
    or schema failure. The graph is bounded and its messages are never read.
    """
    pending = [(error, 0)]
    seen = set()
    failures = []
    while pending:
        current, depth = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if len(seen) > 32 or depth > 8 or not isinstance(current, Exception):
            return RouterSetupError("router_connection_failed")
        if isinstance(current, ExceptionGroup):
            pending.extend((item, depth + 1) for item in current.exceptions)
        else:
            failures.append(_single_failure(current))
        linked = current.__cause__ or current.__context__
        if linked is not None:
            pending.append((linked, depth + 1))
    if not failures:
        return RouterSetupError("router_connection_failed")
    for code in ("router_auth_failed", "router_rate_limited", "router_schema_invalid"):
        selected = next((item for item in failures if item.code == code), None)
        if selected:
            return selected
    return next((item for item in failures if not item.retryable), failures[0])


async def _load_tools(client) -> dict:
    definitions = {}
    cursor = None
    seen_cursors = set()
    for _ in range(10):
        page = await client.list_tools(cursor=cursor)
        tools = getattr(page, "tools", None)
        if not isinstance(tools, (list, tuple)):
            raise RouterSetupError("router_schema_invalid")
        for tool in tools:
            name = getattr(tool, "name", None)
            if name not in {"search", "execute"}:
                continue
            if name in definitions:
                raise RouterSetupError("router_schema_invalid")
            schema = getattr(tool, "input_schema", None)
            description = getattr(tool, "description", None)
            if not isinstance(schema, dict) or schema.get("type") != "object" or not isinstance(description, (str, type(None))):
                raise RouterSetupError("router_schema_invalid")
            properties = schema.get("properties")
            code_schema = properties.get("code") if isinstance(properties, dict) else None
            if (not isinstance(code_schema, dict) or code_schema.get("type") != "string"
                    or not isinstance(schema.get("required"), list) or schema["required"] != ["code"]):
                raise RouterSetupError("router_schema_invalid")
            definitions[name] = {"type": "function", "function": {
                "name": name, "description": description or "", "parameters": schema}}
        cursor = getattr(page, "next_cursor", None)
        if cursor is None:
            if set(definitions) != {"search", "execute"}:
                raise RouterSetupError("router_schema_invalid")
            return definitions
        if not isinstance(cursor, str) or not cursor or len(cursor) > 2048 or cursor in seen_cursors:
            raise RouterSetupError("router_schema_invalid")
        seen_cursors.add(cursor)
    raise RouterSetupError("router_schema_invalid")


@asynccontextmanager
async def open_router(api_key: str, *, url: str, emit=None, client_factory=None,
                      read_timeout_seconds: float = 35):
    """Yield ``(client, function_tool_definitions)`` after bounded setup.

    ``emit(message, **event_fields)`` is a synchronous, optional callback.
    ``client_factory()`` is an injectable async context-manager factory. The
    production default preserves the existing Client/BearerAuth interface.
    Cancellation propagates immediately, including during the one-second wait.
    """
    if client_factory is None:
        def client_factory():
            from mcp import Client
            from mcp.client.oauth import BearerAuth
            return Client(url, auth=BearerAuth(api_key), mode="legacy",
                          read_timeout_seconds=read_timeout_seconds)

    for attempt in range(2):
        yielded = False
        started = time.monotonic()
        try:
            async with client_factory() as client:
                definitions = await _load_tools(client)
                yielded = True
                if emit:
                    emit("Produck initialized; actual search/execute schemas loaded.",
                         provider="Produck", tool="tools/list", status="ok",
                         duration_ms=(time.monotonic() - started) * 1000)
                yield client, definitions
                return
            # An unusual context manager may suppress a setup failure. Never
            # silently repeat it or yield an uninitialized connection.
            raise RouterSetupError("router_connection_failed")
        except Exception as error:
            if yielded:
                raise  # Includes body and __aexit__ errors: never replay work.
            failure = _failure(error)
            if attempt == 0 and failure.retryable:
                if emit:
                    emit("Produck setup encountered a temporary connection failure; retrying once before any router tool runs.",
                         provider="Produck", tool="connection/retry", status="partial",
                         duration_ms=(time.monotonic() - started) * 1000)
                await asyncio.sleep(1)
                continue
            if emit:
                emit(failure.public_message, provider="Produck", tool="tools/list", status="error",
                     duration_ms=(time.monotonic() - started) * 1000)
            raise failure from None
