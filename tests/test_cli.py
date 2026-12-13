import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import pplx_connector as cli


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(cli, "STATE", self.root / "state"))
        self.enterContext(redirect_stdout(io.StringIO()))

    def test_synthetic_keys(self):
        raw = {"a": "test", "t": "00000000-0000-0000-0000-000000000001", "s": "dGVzdA=="}
        tunnel = base64.b64encode(json.dumps(raw).encode()).decode()
        cli.validate_keys(tunnel, "a" * 64)
        for value in (None, "bad!", "e30=", " " + tunnel):
            with self.assertRaises(cli.ConnectorError):
                cli.validate_keys(value, "a" * 64)
        for value in (None, "A" * 64, "a" * 63, "a" * 65):
            with self.assertRaises(cli.ConnectorError):
                cli.validate_keys(tunnel, value)

    @patch.object(sys, "platform", "darwin")
    def test_keychain_password_uses_stdin_and_requires_readback(self):
        secret = "b" * 64
        with patch.object(cli.subprocess, "run", return_value=Mock(returncode=0)) as run, \
                patch.object(cli, "keychain_read", return_value="wrong"):
            with self.assertRaises(cli.ConnectorError):
                cli.keychain_save(cli.MCP_SERVICE, secret)
        self.assertNotIn(secret, str(run.call_args.args))
        self.assertIn(secret.encode(), run.call_args.kwargs["input"])

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_private_settings(self):
        cli.ensure_private_directory()
        self.assertEqual(cli.STATE.stat().st_mode & 0o777, 0o700)
        settings = cli.read_settings()
        cli.write_json("settings.json", settings)
        self.assertEqual(cli.read_settings(), settings)
        self.assertEqual((cli.STATE / "settings.json").stat().st_mode & 0o077, 0)
        cli.STATE.chmod(0o755)
        with self.assertRaises(cli.ConnectorError):
            cli.ensure_private_directory()

    def test_invalid_settings_rejected(self):
        cli.ensure_private_directory()
        for data in ([], {"allowed": "model"}, {"model": "bad model"}, {"reasoning": "bad"}):
            cli.write_json("settings.json", data)
            with self.assertRaises(cli.ConnectorError):
                cli.read_settings()

    @unittest.skipIf(os.name == "nt", "POSIX symlink")
    def test_install_is_repeatable_and_preserves_existing_files(self):
        target = self.root / ".local/bin/pplx-connector"
        with patch.object(Path, "home", return_value=self.root):
            cli.install_command()
            cli.install_command()
            self.assertEqual(target.resolve(), Path(cli.__file__).resolve())
            target.unlink()
            target.write_text("existing")
            with self.assertRaises(cli.ConnectorError):
                cli.install_command()
            self.assertEqual(target.read_text(), "existing")

    def test_duplicate_start_fails_before_reading_keys(self):
        with patch.object(cli, "supervisor_active", return_value=True), \
                patch.object(cli, "keychain_read") as read:
            with self.assertRaises(cli.ConnectorError):
                cli.start()
            read.assert_not_called()

    def test_supervisor_separates_credentials_and_stops_both_children(self):
        payload = dict(settings=cli.read_settings(), pilot="test-api", tunnel="test-tunnel")
        children = [Mock(), Mock()]
        for child in children:
            child.poll.return_value = None
        self.enterContext(patch.object(cli.sys, "stdin", io.StringIO(json.dumps(payload))))
        self.enterContext(patch.object(cli.signal, "signal"))
        self.enterContext(patch.object(cli, "commands", return_value={"MCP": ["m"], "cloudflared": ["c"]}))
        self.enterContext(patch.object(cli, "require_available_ports"))
        self.enterContext(patch.object(cli, "read_session_file", side_effect=[{}, {"id": "test"}]))
        self.enterContext(patch.object(cli.uuid, "uuid4", return_value=Mock(hex="test")))
        self.enterContext(patch.object(cli, "http_status", side_effect=[200, 401]))
        self.enterContext(patch.object(cli.time, "sleep"))
        self.enterContext(patch.dict(os.environ, {"UNRELATED_KEY": "private"}))
        spawn = self.enterContext(patch.object(cli.subprocess, "Popen", side_effect=children))
        stop = self.enterContext(patch.object(cli, "stop_children"))
        self.assertEqual(cli.supervise(), 0)
        stop.assert_called_once_with(children)
        first, second = [call.kwargs["env"] for call in spawn.call_args_list]
        self.assertEqual(first["PILOT_TOKEN"], "test-api")
        self.assertEqual(second["TUNNEL_TOKEN"], "test-tunnel")
        self.assertNotIn("TUNNEL_TOKEN", first)
        self.assertNotIn("PILOT_TOKEN", second)
        self.assertNotIn("UNRELATED_KEY", first | second)
        self.assertFalse((cli.STATE / "status.json").exists())
