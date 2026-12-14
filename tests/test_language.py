import io
import os
import plistlib
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pplx_connector as cli
from bridge import i18n, pplx_codex_text_bridge as bridge


class LanguageTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(cli, "STATE", root / "state"))
        self.enterContext(patch.object(os, "umask"))

    def invoke(self, *args, exit_code=0, main=cli.main):
        with patch.object(sys, "argv", ["pplx-connector", *args]), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            try:
                code = main() or 0
            except SystemExit as result:
                code = result.code
        self.assertEqual(code, exit_code, err.getvalue())
        return out.getvalue() + err.getvalue()

    def test_linux_locale_precedence_and_english_fallback(self):
        with patch.object(sys, "platform", "linux"), patch.dict(os.environ, {"LANG": "ru_RU.UTF-8"}, clear=True):
            self.assertEqual(i18n.system_language(), "ru")
            os.environ["LC_MESSAGES"] = "de_DE.UTF-8"
            self.assertEqual(i18n.system_language(), "en")
            os.environ["LC_ALL"] = "ru_RU"
            self.assertEqual(i18n.system_language(), "ru")
            os.environ["LC_ALL"] = "C"
            self.assertEqual(i18n.system_language(), "en")

    def test_macos_ui_language_beats_terminal_locale(self):
        prefs = cli.STATE.parent / "Library/Preferences/.GlobalPreferences.plist"
        prefs.parent.mkdir(parents=True)
        prefs.write_bytes(plistlib.dumps({"AppleLanguages": ["ru-RU", "en-US"]}))
        with patch.object(sys, "platform", "darwin"), patch.object(Path, "home", return_value=cli.STATE.parent), \
                patch.dict(os.environ, LC_ALL="C"):
            self.assertEqual(i18n.system_language(), "ru")

    @patch.object(i18n, "system_language", return_value="en")
    def test_save_override_and_reset_without_credentials(self, _):
        with patch.object(cli, "keychain_read") as read, patch.object(cli, "keychain_save") as save:
            self.assertIn("Connector is off", self.invoke("status"))
            self.assertFalse(cli.STATE.exists())
            self.assertIn("русский", self.invoke("language", "ru"))
            self.assertIn("Коннектор выключен", self.invoke("status"))
            self.assertIn("Connector is off", self.invoke("status", "--lang=en"))
            self.assertIn("Connector is off", self.invoke("--lang", "auto", "status"))
            self.assertIn("Сохранённый режим: ru", self.invoke("language"))
            self.assertIn("Настроено", self.invoke("setup", "--no-store", "--default-model", "test"))
            self.assertIn("English", self.invoke("language", "auto"))
            self.assertIn("Connector is off", self.invoke("status"))
            self.assertEqual(cli.read_settings()["model"], "test")
            read.assert_not_called()
            save.assert_not_called()

    @patch.object(i18n, "system_language", return_value="ru")
    def test_help_errors_and_saved_english_on_russian_system(self, _):
        self.assertIn("Использование", self.invoke("--help"))
        self.assertIn("неизвестные аргументы", self.invoke("status", "--bad", exit_code=2))
        self.assertIn("недопустимое значение", self.invoke("language", "fr", exit_code=2))
        self.assertIn("English", self.invoke("language", "en"))
        self.assertNotRegex(self.invoke("setup", "--help"), "[А-Яа-я]")
        self.assertIn("invalid choice", self.invoke("language", "fr", exit_code=2))
        self.assertIn("Enter a Codex model ID", self.invoke("setup", "--default-model", "bad!", exit_code=1))
        self.assertIn("язык интерфейса", self.invoke("language", "--lang", "ru", "--help"))

    def test_bridge_diagnostics_use_saved_language_and_one_off_override(self):
        with patch.object(bridge, "state_directory", return_value=cli.STATE), \
                patch.object(bridge, "executable", return_value="codex"), \
                patch.object(bridge, "verify_sandbox", return_value=True):
            self.invoke("language", "ru")
            args = ["--check-sandbox", "--codex-home", str(cli.STATE)]
            self.assertIn("изоляции Codex пройдена", self.invoke(*args, main=bridge.main))
            self.assertIn("isolation check passed", self.invoke(*args, "--lang", "en", main=bridge.main))
