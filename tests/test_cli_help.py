import io
import re
import shlex
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import pplx_connector as cli


class HelpTests(unittest.TestCase):
    def help_text(self, parser, *commands):
        with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as result:
            parser.parse_args([*commands, "--help"])
        self.assertEqual(result.exception.code, 0)
        return output.getvalue()

    def test_reference_covers_public_flags_and_examples_parse(self):
        for language, file in (("ru", "cli.md"), ("en", "cli.en.md")):
            with self.subTest(language=language), patch.object(cli.i18n, "language", language):
                parser = cli.build_parser()
                reference = (cli.ROOT / "docs" / file).read_text(encoding="utf-8")
                root_help = self.help_text(parser)
                self.assertIn(file, root_help)
                for flag in ("--lang", "--version", "--check-updates", "--check-versions"):
                    self.assertIn(flag, root_help)
                    self.assertIn(flag, reference)
                for command in ("install", "language", "update", "setup", "start", "status", "stop"):
                    self.assertIn(command, root_help)
                    self.assertIn("## " + command, reference)
                    info = self.help_text(parser, command)
                    self.assertIn("pplx-connector " + command, info)
                    for flag in re.findall(r"--[a-z-]+", info):
                        self.assertIn(flag, reference)
                for line in reference.splitlines():
                    if line.startswith("pplx-connector "):
                        parser.parse_args(shlex.split(line)[1:])

    def test_setup_examples_and_mutually_exclusive_options(self):
        parser = cli.build_parser()
        args = parser.parse_args("setup --no-store --allow-model A --allow-model B".split())
        self.assertEqual(args.allow_model, ["A", "B"])
        self.assertTrue(args.no_store)
        for command in ("setup --no-store --replace-keys", "setup --replace-keys --replace-tunnel-token",
                        "setup --prompt", "start --no-store", "start --diagnose"):
            with self.subTest(command=command), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                parser.parse_args(command.split())
            self.assertEqual(result.exception.code, 2)
