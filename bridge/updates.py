"""Discover stable Git tags and switch the installed connector checkout."""
import os
import re
import subprocess
import sys
from dataclasses import dataclass

from .i18n import tr
from .system_support import ConnectorError

REPOSITORY = "https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git"
CACHE = "refs/pplx/releases"
LEGACY = {"v0.1.0", "v0.2.0"}
TAG = re.compile(r"v(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


@dataclass(frozen=True)
class Release:
    tag: str
    commit: str
    summary: str

    @property
    def version(self):
        return tuple(map(int, self.tag[1:].split(".")))


def git(root, *args):
    if not (root / ".git").exists():
        raise ConnectorError(tr(
            "Updates require a Git clone. See README.md.",
            "Для обновлений нужна установка через git clone. См. README.ru.md."))
    # A caller may be inside another repository, including a Git hook.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    try:
        proc = subprocess.run(
            ["git", *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
            capture_output=True, timeout=60, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError as error:
        raise ConnectorError(tr(
            "Install Git and open a new terminal.",
            "Установите Git и откройте новый терминал.")) from error
    except subprocess.TimeoutExpired as error:
        raise ConnectorError(tr(
            f"Timed out running git {args[0]}.",
            f"Время ожидания git {args[0]} истекло.")) from error
    if proc.returncode:
        if args[0] == "fetch":
            raise ConnectorError(tr(
                "Could not fetch releases from GitHub. Check your network and repository access.",
                "Не удалось получить версии с GitHub. Проверьте сеть и доступ к репозиторию."))
        if args[0] == "checkout":
            raise ConnectorError(tr(
                "Git could not switch versions. Check git status and resolve local file conflicts.",
                "Git не смог переключить версию. Проверьте git status и конфликты локальных файлов."))
        raise ConnectorError(tr(
            f"Could not run git {args[0]} in {root}. Check git status.",
            f"Не удалось выполнить git {args[0]} в {root}. Проверьте git status."))
    return proc.stdout.rstrip("\n")


def read_tags(root, namespace, *options):
    # The starred fields resolve annotated tags. Lightweight tags point directly at commits.
    fields = "%(objecttype)%00%(objectname)%00%(*objecttype)%00%(*objectname)"
    output = git(root, "for-each-ref", f"--format=%(refname)%00{fields}%00%(subject)", *options, namespace)
    result = []
    for line in output.split("\n"):
        if not line:
            continue
        ref, kind, oid, target_kind, target, subject = line.split("\0", 5)
        tag = ref.removeprefix(namespace + "/")
        if not TAG.fullmatch(tag):
            continue
        if kind == "tag":
            kind, oid = target_kind, target
        if kind != "commit":
            continue
        summary = subject.removeprefix(f"Perplexity Codex Connector {tag}").lstrip(" —-")
        # A bilingual tag subject is written as "English | Русский".
        en, _, ru = summary.partition(" | ")
        if tag == "v0.1.0":
            summary = tr("First release for macOS", "Первый выпуск для macOS")
        elif tag == "v0.2.0":
            summary = tr(en, "Поддержка Linux и Windows, двуязычная документация")
        else:
            summary = tr(en, ru or en)
        summary = "".join(c for c in summary if c.isprintable()) or tr("No description", "Без описания")
        result.append(Release(tag, oid, summary if len(summary) <= 120 else summary[:119] + "…"))
    return sorted(result, key=lambda release: release.version, reverse=True)


def releases(root):
    # Keep published tags separate from local tags, branches and FETCH_HEAD.
    git(root, "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
        "--prune", "--no-prune-tags", REPOSITORY, f"+refs/tags/v*:{CACHE}/v*")
    available = read_tags(root, CACHE)
    if not available:
        raise ConnectorError(tr(
            "No stable vX.Y.Z releases are available yet.",
            "В репозитории пока нет стабильных версий vX.Y.Z."))
    return available


def modified(root):
    return bool(git(root, "status", "--porcelain", "--untracked-files=no"))


def show_version(root):
    matches = read_tags(root, CACHE, "--points-at=HEAD") or read_tags(root, "refs/tags", "--points-at=HEAD")
    name = matches[0].tag if matches else git(root, "rev-parse", "--short", "HEAD")
    print(f"pplx-connector {name}" + (tr(
        " (local changes)",
        " (есть локальные изменения)") if modified(root) else ""))


def show_releases(root):
    available = releases(root)
    head = git(root, "rev-parse", "HEAD")
    current = next((r for r in available if r.commit == head), None)
    latest = available[0]
    name = current.tag if current else tr(f"{head[:10]} (untagged commit)", f"{head[:10]} (вне релиза)")
    print(tr(
        f"Installed: {name}",
        f"Установлено: {name}") + (tr(" (local changes)", " (есть локальные изменения)") if modified(root) else ""))
    print(tr(f"Latest stable release: {latest.tag}\n", f"Последняя стабильная версия: {latest.tag}\n"))
    for release in available:
        labels = []
        if release.commit == head:
            labels.append(tr("installed", "установлена"))
        if release == latest:
            labels.append(tr("latest", "последняя"))
        if release.tag in LEGACY:
            labels.append(tr("no update command", "без update"))
        suffix = f" [{', '.join(labels)}]" if labels else ""
        print(f"  {release.tag}{suffix}  {release.summary}")
    if current == latest:
        print(tr("\nYou have the latest stable release.", "\nУстановлена последняя стабильная версия."))
    elif current:
        print(tr(
            "\nUpdate available. Run pplx-connector update",
            "\nДоступно обновление. Выполните pplx-connector update"))
    print(tr("Select a version: pplx-connector update X.Y.Z", "Выбрать версию: pplx-connector update X.Y.Z"))


def install_dependencies(root, python):
    try:
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", "bridge/requirements.txt"],
            cwd=root, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=300,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ConnectorError(tr(
            "Could not install dependencies in the virtual environment.",
            "Не удалось установить зависимости в виртуальном окружении.")) from error


def update(root, python, version=None):
    tag = "v" + version.removeprefix("v") if version is not None else None
    if tag is not None and not TAG.fullmatch(tag):
        raise ConnectorError(tr(
            "Specify a stable release as X.Y.Z or vX.Y.Z.",
            "Укажите стабильную версию в формате X.Y.Z или vX.Y.Z."))
    if modified(root):
        raise ConnectorError(tr(
            "Save your changes to tracked files before updating. Check git status.",
            "Сохраните изменения отслеживаемых файлов перед обновлением. Проверьте git status."))
    available = releases(root)
    selected = available[0] if tag is None else next((r for r in available if r.tag == tag), None)
    if selected is None:
        raise ConnectorError(tr(
            f"Version {tag} was not found. Run pplx-connector --check-versions.",
            f"Версия {tag} не найдена. Выполните pplx-connector --check-versions."))
    head = git(root, "rev-parse", "HEAD")
    if selected.commit == head:
        print(tr(f"Version {selected.tag} is already installed.", f"Версия {selected.tag} уже установлена."))
        return
    if selected.tag == "v0.1.0" and sys.platform != "darwin":
        raise ConnectorError(tr("Version v0.1.0 supports macOS only.", "Версия v0.1.0 поддерживает только macOS."))
    if tag is None and not any(r.commit == head for r in available):
        if git(root, "merge-base", head, selected.commit) != head:
            raise ConnectorError(tr(
                f"This commit is outside a release. To switch, run pplx-connector update {selected.tag}.",
                f"Текущий коммит вне релиза. Для перехода укажите pplx-connector update {selected.tag}."))
    changed = git(root, "diff", "--name-only", head, selected.commit, "--", "bridge/requirements.txt")
    if changed and python is None:
        raise ConnectorError(tr(
            "Dependencies changed. Create bridge/.venv first using the installation guide.",
            "В новой версии изменились зависимости. Сначала создайте bridge/.venv по инструкции."))
    print(tr(f"Installing {selected.tag}…", f"Установка {selected.tag}…"), flush=True)
    git(root, "checkout", "--detach", "--no-overwrite-ignore", selected.commit)
    if changed:
        try:
            install_dependencies(root, python)
        except (ConnectorError, KeyboardInterrupt) as error:
            git(root, "checkout", "--detach", "--no-overwrite-ignore", head)
            try:
                install_dependencies(root, python)
            except ConnectorError as recovery:
                raise ConnectorError(tr(
                    "Code restored. Repeat the dependency installation step in the setup guide.",
                    "Код возвращён. Повторите установку зависимостей по инструкции.")) from recovery
            raise ConnectorError(tr(
                "Dependency installation failed. Restored the previous version.",
                "Установка зависимостей прервана. Возвращена предыдущая версия.")) from error
    print(tr(
        f"Installed {selected.tag}. Run pplx-connector start to start a session.",
        f"Установлена {selected.tag}. Для запуска выполните pplx-connector start."))
    if selected.tag in LEGACY:
        print(tr(
            f"This release predates update. To return, run stop and then run this command in {root}:",
            f"В этой версии ещё нет update. Для возврата в папке {root} выполните после stop:"))
        print(f"git checkout --detach --no-overwrite-ignore {head}")
        if changed:
            print(tr(
                "Then reinstall the dependencies using your platform guide.",
                "Затем повторите установку зависимостей по инструкции для вашей системы."))
