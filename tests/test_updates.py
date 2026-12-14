import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pplx_connector as cli
from bridge import updates
from bridge.system_support import ConnectorError, acquire_lock


def git(root, *args):
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false", *args],
        cwd=root, check=True, capture_output=True, encoding="utf-8",
    ).stdout.strip()


class UpdateTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(cli.i18n, "system_language", return_value="ru"))
        self.enterContext(patch.object(cli.i18n, "language", "ru"))
        self.source = base / "release source"
        self.root = base / "client"
        self.source.mkdir()
        git(self.source, "init")
        (self.source / "bridge").mkdir()
        (self.source / "bridge/requirements.txt").write_text("one")
        (self.source / ".gitignore").write_text("codex-home/\n.venv/\n*.key\n")
        self.publish("v0.9.0", "Initial release")
        git(base, "clone", "--no-tags", str(self.source), str(self.root))
        self.enterContext(patch.object(updates, "REPOSITORY", str(self.source)))
        self.enterContext(patch.object(cli, "ROOT", self.root))
        self.enterContext(patch.object(cli, "STATE", base / "state"))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def publish(self, tag, message):
        (self.source / "app").write_text(tag)
        git(self.source, "add", ".")
        git(self.source, "commit", "-m", "New build")
        git(self.source, "tag", "-a", tag, "-m", message)

    def invoke(self, *args):
        with patch.object(sys, "argv", ["pplx-connector", *args]), patch.object(os, "umask"):
            return cli.main()

    def test_check_aliases_sort_filter_and_do_not_switch_or_read_credentials(self):
        self.publish("v0.10.0", "New bridge\x1b[2J")
        self.publish("v1.0.0-rc.1", "Preview")
        git(self.root, "tag", "v99.0.0")
        git(self.root, "config", "fetch.pruneTags", "true")
        for flag in ("--check-updates", "--check-versions"):
            with patch.object(cli, "keychain_read") as read, redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.invoke(flag), 0)
                read.assert_not_called()
            text = output.getvalue()
            self.assertLess(text.index("v0.10.0 ["), text.index("v0.9.0 ["))
            self.assertIn("New bridge", text)
            self.assertIn("Initial release", text)
            self.assertIn("Доступно обновление", text)
            for excluded in ("Preview", "v99", "\x1b"):
                self.assertNotIn(excluded, text)
        self.assertEqual(git(self.root, "tag"), "v99.0.0")
        self.invoke("--version")
        self.assertIn("pplx-connector v0.9.0", self.output.getvalue())
        self.assertEqual((self.root / "app").read_text(), "v0.9.0")
        self.assertFalse(cli.STATE.exists())

    def test_release_notes_use_selected_language(self):
        self.publish("v0.10.0", "Browse releases | Просмотр версий")
        for lang, expected, other in (("ru", "Просмотр версий", "Browse releases"),
                                      ("en", "Browse releases", "Просмотр версий")):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.invoke("--lang", lang, "--check-updates"), 0)
                self.assertIn(expected, output.getvalue())
                self.assertNotIn(other, output.getvalue())

    def test_return_command_after_legacy_downgrade(self):
        self.publish("v0.2.0", "Legacy release")
        previous = git(self.root, "rev-parse", "HEAD")
        self.assertEqual(self.invoke("update", "v0.2.0"), 0)
        command = self.output.getvalue().splitlines()[-1].split()
        self.assertEqual(command, ["git", "checkout", "--detach", "--no-overwrite-ignore", previous])
        git(self.root, *command[1:])
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), previous)

    def test_update_switch_back_and_check_offline_from_another_directory(self):
        self.publish("v0.10.0", "Stable")
        git(self.source, "tag", "v0.10.1")
        auth = self.root / "bridge/codex-home/auth.json"
        auth.parent.mkdir()
        auth.write_text("fixture")
        (self.root / "notes").write_text("mine")
        with patch.dict(os.environ, GIT_DIR=str(self.source / ".git")):
            self.assertEqual(self.invoke("update"), 0)
        self.assertEqual((self.root / "app").read_text(), "v0.10.0")
        with patch.object(updates, "REPOSITORY", "unavailable"):
            self.assertEqual(self.invoke("--version"), 0)
            self.assertIn("pplx-connector v0.10.1", self.output.getvalue())
        self.assertEqual(self.invoke("update"), 0)
        self.assertIn("уже установлена", self.output.getvalue())
        self.assertEqual(self.invoke("update", "0.9.0"), 0)
        self.assertEqual((self.root / "app").read_text(), "v0.9.0")
        self.assertEqual(self.invoke("update", "v0.10.0"), 0)
        self.assertEqual(auth.read_text(), "fixture")
        self.assertEqual((self.root / "notes").read_text(), "mine")

    def test_reject_invalid_unknown_or_removed_tag(self):
        for version in ("HEAD", "v1", "--force", "../v0.9.0", "1.0.0\n", "v01.0.0", "1.0.0-rc.1"):
            with self.subTest(version=version), self.assertRaisesRegex(ConnectorError, "формате"):
                updates.update(self.root, None, version)
        with self.assertRaisesRegex(ConnectorError, "не найдена"):
            updates.update(self.root, None, "1.2.3")
        git(self.source, "tag", "-d", "v0.9.0")
        with self.assertRaisesRegex(ConnectorError, "нет стабильных"):
            updates.update(self.root, None)

    def test_failed_fetch_does_not_install_cached_release(self):
        self.publish("v0.10.0", "Available")
        updates.show_releases(self.root)
        with patch.object(updates, "REPOSITORY", str(self.root / "missing")), \
                self.assertRaisesRegex(ConnectorError, "GitHub"):
            updates.update(self.root, None)
        self.assertEqual((self.root / "app").read_text(), "v0.9.0")

    def test_active_session_and_tracked_changes_block_switch(self):
        self.publish("v0.10.0", "Stable")
        cli.ensure_private_directory()
        with (cli.STATE / "supervisor.lock").open("a+b") as lock:
            acquire_lock(lock)
            with self.assertRaisesRegex(ConnectorError, "stop"):
                cli.update(None)
        (self.root / "app").write_text("edited")
        with self.assertRaisesRegex(ConnectorError, "git status"):
            cli.update(None)
        self.assertEqual((self.root / "app").read_text(), "edited")

    def test_conflicting_ignored_file_is_preserved(self):
        (self.source / "test.key").write_text("published")
        git(self.source, "add", "-f", "test.key")
        self.publish("v0.10.0", "Stable")
        (self.root / "test.key").write_text("local")
        with self.assertRaisesRegex(ConnectorError, "конфликты"):
            updates.update(self.root, None)
        self.assertEqual((self.root / "test.key").read_text(), "local")
        self.assertEqual((self.root / "app").read_text(), "v0.9.0")

    def test_dependencies_and_rollback(self):
        (self.source / "bridge/requirements.txt").write_text("two")
        self.publish("v0.10.0", "Different dependencies")
        with self.assertRaisesRegex(ConnectorError, "venv"):
            updates.update(self.root, None)
        seen = []

        def install(root, python):
            seen.append((root / "bridge/requirements.txt").read_text())
            if len(seen) == 1:
                raise ConnectorError("pip failed")

        with patch.object(updates, "install_dependencies", side_effect=install):
            with self.assertRaisesRegex(ConnectorError, "Возвращена"):
                updates.update(self.root, sys.executable)
            self.assertEqual((self.root / "app").read_text(), "v0.9.0")
            updates.update(self.root, sys.executable)
        self.assertEqual(seen, ["two", "one", "two"])

    def test_no_implicit_downgrade_of_unreleased_commit(self):
        (self.root / "app").write_text("development")
        git(self.root, "commit", "-am", "Work in progress")
        with self.assertRaisesRegex(ConnectorError, "вне релиза"):
            updates.update(self.root, None)
        self.assertEqual((self.root / "app").read_text(), "development")

    def test_combined_query_and_mutation_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
            self.invoke("--check-updates", "update")
        self.assertEqual(result.exception.code, 2)
        self.assertFalse(cli.STATE.exists())
