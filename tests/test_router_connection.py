"""Offline MCP startup recovery checks. No SDK import or provider access."""
import asyncio
import copy
import errno
import json
from pathlib import Path
import socket
import ssl
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import router_connection as connection


SECRET = "FAKE_ROUTER_SECRET_SHOULD_NEVER_APPEAR"


def tool(name):
    return SimpleNamespace(name=name, description="Synthetic public router tool", input_schema={
        "type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]})


def page(names=("search", "execute"), cursor=None):
    return SimpleNamespace(tools=[tool(name) for name in names], next_cursor=cursor)


class Client:
    def __init__(self, *, enter_error=None, pages=None, exit_error=None):
        self.enter_error = enter_error
        self.exit_error = exit_error
        self.entered = 0
        self.exited = []
        self.list_tools = AsyncMock(side_effect=pages or [page()])
        self.call_tool = AsyncMock(return_value="synthetic execution")

    async def __aenter__(self):
        self.entered += 1
        if self.enter_error:
            raise self.enter_error
        return self

    async def __aexit__(self, *details):
        self.exited.append(details)
        if self.exit_error:
            raise self.exit_error
        return False


class RouterConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def open(self, clients, *, body=None):
        factory = Mock(side_effect=clients)
        events = []
        def emit(message, **fields):
            events.append({"message": message, **fields})
        with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
            async with connection.open_router(SECRET, url="https://router.example/mcp", emit=emit,
                                               client_factory=factory) as opened:
                if body:
                    await body(*opened)
        return factory, events, sleep

    async def test_paginated_setup_yields_original_schemas_without_executing_tools(self):
        client = Client(pages=[page(("search",), "next"), page(("execute",))])
        async def check(opened, definitions):
            self.assertIs(opened, client)
            self.assertEqual(set(definitions), {"search", "execute"})
            self.assertEqual(definitions["search"]["function"]["parameters"], tool("search").input_schema)
        factory, events, sleep = await self.open([client], body=check)
        self.assertEqual(factory.call_count, 1)
        self.assertEqual(client.list_tools.await_args_list[0].kwargs, {"cursor": None})
        self.assertEqual(client.list_tools.await_args_list[1].kwargs, {"cursor": "next"})
        client.call_tool.assert_not_awaited()
        self.assertEqual(len(client.exited), 1)
        self.assertEqual(events[0]["tool"], "tools/list")
        sleep.assert_not_awaited()

    async def test_connection_reset_gets_one_new_client_before_yield(self):
        first = Client(enter_error=ConnectionResetError(SECRET))
        second = Client()
        factory, events, sleep = await self.open([first, second])
        self.assertEqual(factory.call_count, 2)
        self.assertEqual(first.exited, [])  # Failed __aenter__ owns its cleanup.
        first.list_tools.assert_not_awaited()
        self.assertEqual(len(second.exited), 1)
        self.assertEqual([event["tool"] for event in events], ["connection/retry", "tools/list"])
        self.assertNotIn(SECRET, json.dumps(events))
        sleep.assert_awaited_once_with(1)

    async def test_list_timeout_closes_failed_context_before_retry(self):
        first = Client(pages=[TimeoutError(SECRET)])
        second = Client()
        factory, _, sleep = await self.open([first, second])
        self.assertEqual(factory.call_count, 2)
        self.assertEqual(len(first.exited), 1)
        self.assertIs(first.exited[0][0], TimeoutError)
        self.assertEqual(second.list_tools.await_count, 1)
        sleep.assert_awaited_once_with(1)

    async def test_two_503_failures_stop_and_expose_only_safe_metadata(self):
        clients = [Client(enter_error=HTTPError("https://secret.example/" + SECRET, 503, SECRET, {}, None)) for _ in range(2)]
        factory = Mock(side_effect=clients)
        events = []
        with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
            with self.assertRaises(connection.RouterSetupError) as caught:
                async with connection.open_router(SECRET, url="https://router.example", client_factory=factory,
                    emit=lambda message, **fields: events.append({"message": message, **fields})):
                    self.fail("Failed setup must never yield")
        error = caught.exception
        self.assertEqual(factory.call_count, 2)
        self.assertEqual((error.code, error.provider_status, error.retryable), ("router_unavailable", 503, True))
        self.assertNotIn(SECRET, str(error) + repr(error) + json.dumps(events))
        self.assertEqual(events[-1]["status"], "error")
        sleep.assert_awaited_once_with(1)

    async def test_auth_rate_limit_and_other_http_rejections_never_retry(self):
        for status, code in ((401, "router_auth_failed"), (403, "router_auth_failed"),
                             (429, "router_rate_limited"), (404, "router_request_rejected"), (400, "router_request_rejected")):
            with self.subTest(status=status):
                factory = Mock(return_value=Client(enter_error=HTTPError("https://example.org", status, SECRET, {}, None)))
                with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
                    with self.assertRaises(connection.RouterSetupError) as caught:
                        async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                            self.fail("Failed setup must never yield")
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(caught.exception.provider_status, status)
                self.assertFalse(caught.exception.retryable)
                self.assertEqual(factory.call_count, 1)
                sleep.assert_not_awaited()

    async def test_nested_transient_group_can_retry_but_auth_in_group_prevents_it(self):
        group = ExceptionGroup(SECRET, [ExceptionGroup(SECRET, [TimeoutError(SECRET)]), ConnectionResetError(SECRET)])
        factory, _, _ = await self.open([Client(enter_error=group), Client()])
        self.assertEqual(factory.call_count, 2)
        failure = ExceptionGroup(SECRET, [TimeoutError(SECRET), HTTPError("https://example.org", 403, SECRET, {}, None)])
        factory = Mock(return_value=Client(enter_error=failure))
        with self.assertRaises(connection.RouterSetupError) as caught:
            async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                self.fail("Failed setup must never yield")
        self.assertEqual(caught.exception.code, "router_auth_failed")
        self.assertEqual(factory.call_count, 1)

    async def test_cleanup_timeout_cannot_turn_auth_failure_into_retry(self):
        auth = HTTPError("https://example.org", 401, SECRET, {}, None)
        client = Client(pages=[auth], exit_error=TimeoutError(SECRET))
        factory = Mock(return_value=client)
        with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
            with self.assertRaises(connection.RouterSetupError) as caught:
                async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                    self.fail("Failed setup must never yield")
        self.assertEqual(caught.exception.code, "router_auth_failed")
        self.assertEqual(factory.call_count, 1)
        sleep.assert_not_awaited()

    async def test_body_failure_after_tool_execution_never_reopens_or_replays(self):
        client = Client()
        factory = Mock(return_value=client)
        failure = TimeoutError(SECRET)
        with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
            with self.assertRaises(TimeoutError) as caught:
                async with connection.open_router(SECRET, url="https://router.example", client_factory=factory) as (opened, _):
                    await opened.call_tool("execute", {"code": "synthetic only"})
                    raise failure
        self.assertIs(caught.exception, failure)
        self.assertEqual(factory.call_count, 1)
        client.call_tool.assert_awaited_once()
        sleep.assert_not_awaited()

    async def test_successful_body_exit_failure_is_never_retried(self):
        failure = ConnectionResetError(SECRET)
        client = Client(exit_error=failure)
        factory = Mock(return_value=client)
        with self.assertRaises(ConnectionResetError) as caught:
            async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                pass
        self.assertIs(caught.exception, failure)
        self.assertEqual(factory.call_count, 1)

    async def test_cancellation_during_enter_list_and_backoff_is_not_retried(self):
        for phase in ("enter", "list", "backoff"):
            with self.subTest(phase=phase):
                client = (Client(enter_error=asyncio.CancelledError()) if phase == "enter" else
                          Client(pages=[asyncio.CancelledError()]) if phase == "list" else
                          Client(enter_error=TimeoutError(SECRET)))
                factory = Mock(return_value=client)
                with patch.object(connection.asyncio, "sleep", new=AsyncMock(side_effect=asyncio.CancelledError())):
                    with self.assertRaises(asyncio.CancelledError):
                        async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                            self.fail("Cancelled setup must never yield")
                self.assertEqual(factory.call_count, 1)
                self.assertEqual(len(client.exited), 1 if phase == "list" else 0)

    async def test_bad_or_missing_tool_schema_and_nonprogressing_pagination_do_not_retry(self):
        malformed = page()
        malformed.tools[0].input_schema = {"type": "array"}
        cases = [[page(("search",))], [malformed], [SimpleNamespace(tools=None)],
                 [page(("search",), "repeat"), page((), "repeat")],
                 [page(("search",), "0"), *[page((), str(index)) for index in range(1, 10)]]]
        for pages in cases:
            with self.subTest(pages=len(pages)):
                client = Client(pages=pages)
                factory = Mock(return_value=client)
                with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
                    with self.assertRaises(connection.RouterSetupError) as caught:
                        async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                            self.fail("Invalid definitions must never yield")
                self.assertEqual(caught.exception.code, "router_schema_invalid")
                self.assertEqual(factory.call_count, 1)
                self.assertEqual(len(client.exited), 1)
                client.call_tool.assert_not_awaited()
                sleep.assert_not_awaited()

    async def test_incompatible_code_schema_never_yields_retries_or_executes(self):
        valid = tool("search").input_schema
        cases = [
            {"type": "object", "required": ["code"]},
            {"type": "object", "properties": {}, "required": ["code"]},
            {**valid, "properties": {"code": {"type": "number"}}},
            {**valid, "properties": {"code": {"type": ["string", "null"]}}},
            {**valid, "properties": {"code": "string"}},
            {**valid, "required": ["code", "extra"]},
            {**valid, "required": ["code", "code"]},
            {key: value for key, value in valid.items() if key != "required"},
            *[{**valid, "required": required} for required in (None, "code", [], {}, [1], ["other"])],
        ]
        for name in ("search", "execute"):
            for schema in cases:
                with self.subTest(tool=name, schema=schema):
                    advertised = page()
                    next(item for item in advertised.tools if item.name == name).input_schema = copy.deepcopy(schema)
                    client = Client(pages=[advertised])
                    factory = Mock(return_value=client)
                    with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
                        with self.assertRaises(connection.RouterSetupError) as caught:
                            async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                                self.fail("Incompatible code transport must never yield")
                    self.assertEqual(caught.exception.code, "router_schema_invalid")
                    self.assertFalse(caught.exception.retryable)
                    self.assertEqual(factory.call_count, 1)
                    self.assertEqual(len(client.exited), 1)
                    client.call_tool.assert_not_awaited()
                    sleep.assert_not_awaited()

    async def test_duplicate_required_tool_definitions_are_rejected_even_across_pages(self):
        cases = [
            [page(("search", "search", "execute"))],
            [page(("search", "execute", "execute"))],
            [page(("search",), "next"), page(("search", "execute"))],
            [page(("execute",), "next"), page(("search", "execute"))],
        ]
        for pages in cases:
            with self.subTest(pages=len(pages), first=[item.name for item in pages[0].tools]):
                client = Client(pages=pages)
                factory = Mock(return_value=client)
                with patch.object(connection.asyncio, "sleep", new=AsyncMock()) as sleep:
                    with self.assertRaises(connection.RouterSetupError) as caught:
                        async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                            self.fail("Ambiguous tool definitions must never yield")
                self.assertEqual(caught.exception.code, "router_schema_invalid")
                self.assertFalse(caught.exception.retryable)
                self.assertEqual(factory.call_count, 1)
                self.assertEqual(len(client.exited), 1)
                client.call_tool.assert_not_awaited()
                sleep.assert_not_awaited()

    async def test_policy_unknown_tls_and_permanent_dns_errors_do_not_retry(self):
        errors = [ValueError(SECRET), PermissionError(SECRET), RuntimeError(SECRET),
                  ssl.SSLCertVerificationError(SECRET), socket.gaierror(socket.EAI_NONAME, SECRET),
                  URLError(SECRET), OSError(errno.ENOENT, SECRET)]
        for error in errors:
            with self.subTest(kind=type(error).__name__):
                factory = Mock(return_value=Client(enter_error=error))
                with self.assertRaises(connection.RouterSetupError) as caught:
                    async with connection.open_router(SECRET, url="https://router.example", client_factory=factory):
                        self.fail("Failed setup must never yield")
                self.assertEqual(factory.call_count, 1)
                self.assertFalse(caught.exception.retryable)
                self.assertNotIn(SECRET, str(caught.exception))

    async def test_supported_transport_types_and_temporary_dns_retry_once(self):
        ReadTimeout = type("ReadTimeout", (Exception,), {"__module__": "httpx2"})
        ConnectError = type("ConnectError", (Exception,), {"__module__": "httpcore2"})
        errors = [ReadTimeout(SECRET), ConnectError(SECRET), URLError(ConnectionRefusedError(SECRET)),
                  socket.gaierror(socket.EAI_AGAIN, SECRET)]
        for error in errors:
            with self.subTest(kind=type(error).__name__):
                factory, _, sleep = await self.open([Client(enter_error=error), Client()])
                self.assertEqual(factory.call_count, 2)
                sleep.assert_awaited_once_with(1)

    async def test_default_lazy_factory_preserves_sdk_interface(self):
        mcp = ModuleType("mcp")
        mcp.Client = Mock(return_value=Client())
        oauth = ModuleType("mcp.client.oauth")
        oauth.BearerAuth = Mock(return_value=object())
        with patch.dict(sys.modules, {"mcp": mcp, "mcp.client": ModuleType("mcp.client"), "mcp.client.oauth": oauth}):
            async with connection.open_router(SECRET, url="https://router.example/mcp"):
                pass
        oauth.BearerAuth.assert_called_once_with(SECRET)
        mcp.Client.assert_called_once_with("https://router.example/mcp", auth=oauth.BearerAuth.return_value,
                                          mode="legacy", read_timeout_seconds=35)


if __name__ == "__main__":
    unittest.main()
