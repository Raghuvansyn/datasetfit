"""Offline local-planner contract tests; never invoke Codex or real providers."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codex_gateway import EventReader, PlannerError, build_command, planner_response, subprocess_environment
from mcp_gateway import configuration, ready, request_model


FINAL = {"action": "final", "tool": "", "code": "", "content": '{"summary":"No results","candidates":[]}'}


class Sink:
    def write(self, data):
        self.data = data

    async def drain(self):
        pass

    def close(self):
        pass


class FakeProcess:
    def __init__(self, lines, *, hang=False):
        self.stdin = Sink()
        self.stdout = asyncio.StreamReader()
        self.stderr = asyncio.StreamReader()
        for line in lines:
            self.stdout.feed_data(json.dumps(line).encode() + b"\n")
        if not hang:
            self.stdout.feed_eof()
        self.stderr.feed_eof()
        self.returncode = None if hang else 0
        self.pid = 123456

    async def wait(self):
        self.returncode = 0
        return 0


class CodexPlannerTests(unittest.TestCase):
    def test_command_removes_external_tools_and_environment_secrets(self):
        command = build_command("/mock/codex", Path("/tmp/work"), Path("/tmp/work/schema.json"))
        self.assertIn("--ignore-user-config", command)
        self.assertIn("mcp_servers={}", command)
        self.assertIn("read-only", command)
        self.assertIn("shell_tool", command)
        self.assertIn("hooks", command)
        self.assertNotIn("--trust", command)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", command)
        clean = subprocess_environment({"HOME": "/existing/home", "PATH": "/bin",
            "PRODUCK_API_KEY": "fake-secret", "PRODUCK_API_KEY_FILE": "/private/fake.key",
            "MODEL_API_KEY": "fake-model", "OPENAI_API_KEY": "fake-openai", "CODEX_ACCESS_TOKEN": "fake-token"})
        self.assertEqual(clean, {"HOME": "/existing/home", "PATH": "/bin"})

    def test_reasoning_and_diagnostics_are_ignored_unknown_usage_stays_unknown(self):
        reader = EventReader()
        reader.accept({"type": "item.completed", "item": {"type": "reasoning", "text": "SENSITIVE_MOCK_TEXT"}})
        reader.accept({"type": "error", "message": "SENSITIVE_MOCK_ERROR"})
        reader.accept({"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(FINAL)}})
        reader.accept({"type": "turn.completed", "usage": {"input_tokens": 12, "output_tokens": 4}})
        result = reader.response()
        self.assertEqual(result["usage"], {"prompt_tokens": 12, "completion_tokens": 4})
        self.assertNotIn("SENSITIVE", json.dumps(result))
        self.assertNotIn("SENSITIVE", repr(vars(reader)))

    def test_tool_action_is_proposed_but_unexpected_execution_is_rejected(self):
        reader = EventReader()
        action = {"action": "tool", "tool": "search", "code": "async () => []", "content": ""}
        reader.accept({"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(action)}})
        reader.accept({"type": "turn.completed"})
        result = reader.response()
        self.assertEqual(result["choices"][0]["message"]["tool_calls"][0]["function"]["name"], "search")
        with self.assertRaises(PlannerError):
            reader.accept({"type": "item.started", "item": {"type": "command_execution", "command": "mock"}})

    def test_private_dummy_key_file_is_app_config_only_and_no_api_model_key_needed(self):
        with tempfile.TemporaryDirectory() as directory:
            key_path = Path(directory) / "test-only.key"
            key_path.write_text("fake-unit-test-key\n")
            with patch.dict(os.environ, {"MODEL_BACKEND": "codex", "CODEX_BIN": sys.executable,
                                        "PRODUCK_API_KEY_FILE": str(key_path)}, clear=True):
                config = configuration()
            self.assertTrue(ready(config))
            self.assertEqual(config["produck"], "fake-unit-test-key")
            self.assertEqual(config["model_key"], "")

    def test_mocked_subprocess_response_and_secret_isolation(self):
        async def scenario():
            process = FakeProcess([
                {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(FINAL)}},
                {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 3}}])
            with patch("codex_gateway.asyncio.create_subprocess_exec", new=AsyncMock(return_value=process)) as create, \
                 patch.dict(os.environ, {"PRODUCK_API_KEY": "fake-secret"}):
                result = await planner_response({"codex_bin": "/mock/codex"}, [{"role": "user", "content": "mock task"}], [])
            self.assertNotIn("PRODUCK_API_KEY", create.call_args.kwargs["env"])
            self.assertEqual(json.loads(result["choices"][0]["message"]["content"])["candidates"], [])
        asyncio.run(scenario())

    def test_timeout_terminates_the_local_child(self):
        async def scenario():
            process = FakeProcess([], hang=True)
            with patch("codex_gateway.asyncio.create_subprocess_exec", new=AsyncMock(return_value=process)), \
                 patch("codex_gateway.PLANNER_TIMEOUT", 0.01), patch("codex_gateway.os.killpg") as kill:
                with self.assertRaises(PlannerError):
                    await planner_response({"codex_bin": "/mock/codex"}, [], [])
                kill.assert_called_once()
        asyncio.run(scenario())

    def test_dispatch_selects_codex_and_redacts_returned_secrets(self):
        async def scenario():
            config = {"model_backend": "codex", "produck": "fake-router", "model_key": ""}
            with patch("codex_gateway.planner_response", new=AsyncMock(return_value={"content": "fake-router"})) as planner, \
                 patch("mcp_gateway.model_request") as hosted:
                result = await request_model(config, [], [])
            planner.assert_awaited_once()
            hosted.assert_not_called()
            self.assertEqual(result, {"content": "[REDACTED]"})
        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
