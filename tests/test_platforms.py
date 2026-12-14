import base64
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pplx_connector as cli
from bridge import system_support as support


class SystemTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(cli, "STATE", Path(tmp) / "test state"))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        cli.ensure_private_directory()

    def test_setup_without_storage(self):
        with patch.object(cli, "keychain_read") as read, patch.object(cli, "keychain_save") as save, \
                patch.object(sys, "argv", ["cli", "setup", "--no-store", "--default-model", "test"]), \
                patch.object(os, "umask"):
            cli.main()
        read.assert_not_called()
        save.assert_not_called()
        self.assertEqual(cli.read_settings()["model"], "test")

    def test_prompt_never_reads_or_persists_secrets(self):
        raw = {"a": "test", "t": "00000000-0000-0000-0000-000000000001", "s": "dGVzdA=="}
        values = [base64.b64encode(json.dumps(raw).encode()).decode(), "e" * 64]
        with patch.object(cli, "keychain_read") as read, patch.object(cli, "keychain_save") as save, \
                patch.object(sys.stdin, "isatty", return_value=True), \
                patch.object(cli.getpass, "getpass", side_effect=values):
            self.assertEqual(cli.credentials(prompt=True), values)
        read.assert_not_called()
        save.assert_not_called()
        self.assertEqual(list(cli.STATE.iterdir()), [])

    def test_linux_secrets_pass_through_stdin(self):
        response = subprocess.CompletedProcess([], 0, stdout=b"fixture", stderr=b"")
        with patch.object(subprocess, "run", return_value=response) as run:
            support.secret_service("test", "fixture")
            self.assertNotIn("fixture", run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs["input"], b"fixture")
            self.assertEqual(support.secret_service("test"), "fixture")

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_dpapi_round_trip(self):
        cli.keychain_save(cli.MCP_SERVICE, "e" * 64)
        self.assertEqual(cli.keychain_read(cli.MCP_SERVICE), "e" * 64)
        self.assertNotIn(b"e" * 64, (cli.STATE / "MCP.dpapi").read_bytes())

    def test_managed_session_lifecycle(self):
        with socket.socket() as a, socket.socket() as b:
            a.bind(("127.0.0.1", 0))
            b.bind(("127.0.0.1", 0))
            ports = [s.getsockname()[1] for s in (a, b)]
        for field, port in zip(("MCP_PORT", "METRICS_PORT"), ports):
            self.enterContext(patch.object(cli, field, port))
        self.enterContext(patch.dict(os.environ, TEST_STATE_DIR=str(cli.STATE),
                                     TEST_MCP_PORT=str(ports[0]), TEST_TUNNEL_PORT=str(ports[1])))
        self.enterContext(patch.object(cli, "__file__", str(Path(__file__).with_name("session_fixture.py"))))
        self.enterContext(patch.object(cli, "commands"))
        self.enterContext(patch.object(cli, "credentials", return_value=("tunnel-fixture", "mcp-fixture")))
        processes = []
        popen = subprocess.Popen

        def spawn(*args, **kwargs):
            kwargs["stderr"] = None
            process = popen(*args, **kwargs)
            processes.append(process)
            return process

        try:
            with patch.object(subprocess, "Popen", side_effect=spawn):
                cli.write_atomic(cli.STATE / "language", b"en\n")
                with patch.object(cli.i18n, "language", "ru"):
                    cli.start()
                self.assertIn("Коннектор включён", self.output.getvalue())
                self.assertTrue(cli.supervisor_active())
                self.assertEqual(cli.read_session_file("status.json")["state"], "ready")
                cli.status()
                with self.assertRaises(cli.ConnectorError):
                    cli.start()
        finally:
            cli.stop()
            for proc in processes:
                proc.wait(timeout=10)
        self.assertFalse(cli.supervisor_active())
        self.assertFalse((cli.STATE / "status.json").exists())
        self.assertTrue(all(cli.http_status(port, "/") is None for port in ports))

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_windows_install_preserves_user_path(self):
        import winreg
        import ctypes
        root = cli.STATE / "project"
        python = root / "bridge/.venv/Scripts/python.exe"
        python.parent.mkdir(parents=True)
        python.touch()
        with patch.object(cli, "ROOT", root), patch.object(winreg, "CreateKeyEx"), \
                patch.object(winreg, "QueryValueEx", return_value=("%APPDATA%\\tools", winreg.REG_EXPAND_SZ)), \
                patch.object(winreg, "SetValueEx") as write, \
                patch.object(ctypes.windll.user32, "SendMessageTimeoutW"):
            cli.install_command()
            self.assertEqual(write.call_args.args[-1], "%APPDATA%\\tools;" + str(root / "bin"))
            self.assertEqual(write.call_args.args[-2], winreg.REG_EXPAND_SZ)
