"""Language selection for both local command-line entry points."""
import argparse
import locale
import os
import plistlib
import sys
from contextlib import contextmanager
from pathlib import Path

LANGUAGES = ("auto", "en", "ru")
language = "en"


def tr(en, ru):
    return ru if language == "ru" else en


def system_language():
    if sys.platform == "win32":
        import ctypes
        # The primary language occupies the low ten bits of a Windows LANGID.
        return "ru" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x19 else "en"
    if sys.platform == "darwin":
        try:
            with (Path.home() / "Library/Preferences/.GlobalPreferences.plist").open("rb") as prefs:
                primary = plistlib.load(prefs)["AppleLanguages"][0]
            return "ru" if primary.lower().split("-")[0] == "ru" else "en"
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, plistlib.InvalidFileException):
            pass
    name = (os.getenv("LC_ALL") or os.getenv("LC_MESSAGES") or os.getenv("LANG")
            or locale.setlocale(locale.LC_CTYPE))
    return "ru" if name.lower().startswith(("ru_", "ru-", "ru.", "russian")) or name == "ru" else "en"


def saved_language(state):
    try:
        preference = (state / "language").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return "auto"
    return preference if preference in LANGUAGES else "auto"


def select(preference):
    global language
    language = system_language() if preference == "auto" else preference


def add_language_flag(parser):
    parser.add_argument("--lang", choices=LANGUAGES, help=tr(
        "Use this language for one command. Save a preference with pplx-connector language.",
        "Язык на один запуск. Для сохранения используйте pplx-connector language."))


# argparse uses gettext internally, including for errors raised before dispatch.
_ARGPARSE_RU = {
    "usage: ": "Использование: ",
    "positional arguments": "позиционные аргументы",
    "options": "параметры",
    "subcommands": "команды",
    "show this help message and exit": "показать справку и выйти",
    "%(prog)s: error: %(message)s\n": "%(prog)s: ошибка: %(message)s\n",
    "argument %(argument_name)s: %(message)s": "аргумент %(argument_name)s: %(message)s",
    "unrecognized arguments: %s": "неизвестные аргументы: %s",
    "not allowed with argument %s": "несовместим с аргументом %s",
    "expected one argument": "нужно одно значение",
    "ignored explicit argument %r": "лишнее значение %r",
    "invalid choice: %(value)r (choose from %(choices)s)": "недопустимое значение %(value)r (варианты: %(choices)s)",
    "invalid choice: %(value)r, maybe you meant %(closest)r? (choose from %(choices)s)":
        "недопустимое значение %(value)r. Возможно, вы имели в виду %(closest)r? Варианты: %(choices)s",
    "ambiguous option: %(option)s could match %(matches)s": "неоднозначный флаг %(option)s. Варианты: %(matches)s",
}


@contextmanager
def cli_language(state):
    """Resolve --lang before help or a subcommand, leaving stored settings unchanged."""
    previous, gettext = language, argparse._
    try:
        select(saved_language(state))
        argparse._ = lambda msg: _ARGPARSE_RU.get(msg, msg) if language == "ru" else msg
        flags = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
        add_language_flag(flags)
        args, remaining = flags.parse_known_args()
        if args.lang:
            select(args.lang)
        yield remaining
    finally:
        select(previous)
        argparse._ = gettext
