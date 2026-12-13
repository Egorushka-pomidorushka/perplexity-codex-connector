import io
import os
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from starlette.testclient import TestClient

from bridge import pplx_codex_text_bridge as bridge


def session():
    instance = bridge.TextSession("codex", {}, ["extra"], "primary", "medium")
    instance.run_codex = AsyncMock(return_value={"status": "ok", "answer": "test"})
    return instance


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_defaults_and_overrides(self):
        s = session()
        for model, effort, selected, expected in [
            ("default", "default", "primary", "medium"), ("extra", "high", "extra", "high")
        ]:
            await s.ask("question", "", model, effort)
            self.assertEqual(s.run_codex.call_args.args[2], selected)
            self.assertEqual(s.run_codex.call_args.kwargs["reasoning"], expected)

    async def test_rejected_fields_do_not_spend_quota(self):
        s = session()
        for q, ctx, model, effort, error in [
            (" ", "", "default", "low", "invalid_question"),
            ("я" * 1025, "", "default", "low", "invalid_question"),
            ("q", "é" * 4097, "primary", "low", "context_too_large"),
            ("q", "", "other", "low", "invalid_model"),
            ("q", "", "primary", "unknown", "invalid_reasoning"),
        ]:
            self.assertEqual((await s.ask(q, ctx, model, effort))["status"], error)
        s.run_codex.assert_not_awaited()
        self.assertEqual(s.remaining, 10)
        result = await s.ask("я" * 1024, "é" * 4096, "default")
        self.assertEqual(result["status"], "ok")

    async def test_busy_expired_and_exhausted(self):
        s = session()
        async with s.running:
            self.assertEqual((await s.ask("q", "", "default"))["status"], "busy")
        for _ in range(10):
            await s.ask("q", "", "default")
        self.assertEqual((await s.ask("q", "", "default"))["status"], "session_closed")
        self.assertEqual(s.run_codex.await_count, 10)
        s = session()
        s.deadline = 0
        self.assertEqual((await s.ask("q", "", "default"))["status"], "session_closed")
        s.run_codex.assert_not_awaited()

    async def test_text_on_stdin_and_ephemeral_workspace(self):
        s = bridge.TextSession("codex", {}, [])
        proc = Mock(returncode=0)
        proc.communicate = AsyncMock(return_value=(b"", b""))

        async def fake_exec(*args, **kwargs):
            self.assertNotIn("sample-text", str(args))
            self.assertIn("--ephemeral", args)
            self.assertIn("--ignore-user-config", args)
            self.assertIn('web_search="disabled"', args)
            self.assertTrue(set(bridge.policy_flags("codex")).issubset(args))
            output = Path(args[args.index("--output-last-message") + 1])
            output.write_bytes(b"a" * 4095 + "ё".encode())
            return proc

        with patch.object(bridge.asyncio, "create_subprocess_exec", side_effect=fake_exec) as spawn:
            result = await s.run_codex("q", "sample-text", "default", 2)
        self.assertIn(b"sample-text", proc.communicate.call_args.args[0])
        self.assertFalse(spawn.call_args.kwargs["cwd"].exists())
        self.assertTrue(result["truncated"])
        self.assertEqual(result["answer"], "a" * 4095)

    async def test_timeout_reaps_process(self):
        proc = Mock(returncode=None)
        proc.communicate = AsyncMock(side_effect=TimeoutError)
        proc.wait = AsyncMock()
        with patch.object(bridge.asyncio, "create_subprocess_exec", return_value=proc):
            result = await bridge.TextSession("codex", {}, []).run_codex("q", "", "default", 1)
        self.assertEqual(result, {"status": "timeout"})
        proc.kill.assert_called_once()
        proc.wait.assert_awaited_once()


class BridgeTests(unittest.TestCase):
    def test_isolated_environment(self):
        with patch.dict(os.environ, {"PILOT_TOKEN": "fixture", "TUNNEL_TOKEN": "fixture",
                                     "OPENAI_API_KEY": "fixture", "PATH": "/bin"}, clear=True):
            self.assertEqual(bridge.runner_environment("/tmp/profile"),
                             {"PATH": "/bin", "CODEX_HOME": "/tmp/profile"})

    def test_sandbox_failure_prevents_listener(self):
        with patch.object(sys, "argv",
                          ["bridge", "--codex-home", "."]), \
                patch.dict(os.environ, {"PILOT_TOKEN": "a" * 64}), \
                patch.object(bridge, "executable", return_value="codex"), \
                patch.object(bridge, "verify_sandbox", return_value=False), \
                patch.object(bridge.os, "umask"), patch.object(bridge, "serve") as serve, \
                redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            bridge.main()
        self.assertEqual(result.exception.code, 1)
        serve.assert_not_called()

    def test_mcp_auth_and_tool_call(self):
        s = session()
        token = "a" * 64
        auth = ("Authorization", "Bearer " + token)
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "ask_codex", "arguments": {"question": "hello"}}}
        with TestClient(bridge.build_app(token, s), base_url="http://127.0.0.1:8790") as client:
            client.headers["accept"] = "application/json, text/event-stream"
            for headers in ([], [("Authorization", "Bearer wrong")], [auth, auth]):
                response = client.post("/mcp", headers=headers, json=request)
                self.assertEqual(response.status_code, 401)
            s.run_codex.assert_not_awaited()
            response = client.post("/mcp", headers=[auth], json=request)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["result"]["structuredContent"]["answer"], "test")
            s.run_codex.assert_awaited_once()

    def test_platform_profiles_restrict_read_access(self):
        import tomllib
        for platform in ("darwin", "linux", "win32"):
            with patch.object(bridge.sys, "platform", platform):
                flags = bridge.policy_flags("codex")
            config = tomllib.loads("\n".join(flags[1::2]))
            profile = config["permissions"][bridge.PROFILE]
            self.assertFalse(profile["network"]["enabled"])
            paths = profile["filesystem"]
            self.assertEqual(paths[":root"], "deny")
            self.assertEqual(paths[":workspace_roots"], "read")
            if platform == "win32":
                self.assertEqual(config["windows"]["sandbox"], "mxc")
            if platform == "linux":
                self.assertEqual(paths[str(Path("codex").resolve())], "read")
