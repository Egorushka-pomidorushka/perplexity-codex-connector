#!/usr/bin/env python3
"""Start and stop the Perplexity → Codex connector on macOS, Linux and Windows."""

import argparse
import base64
import getpass
import http.client
import json
import os
import re
import signal
import socket
import stat
import subprocess
import sys
import time
import uuid
import warnings
from contextlib import suppress
from pathlib import Path

from bridge import i18n, updates
from bridge.i18n import tr
from bridge.platform_runtime import child_environment, executable
from bridge.system_support import (
    ConnectorError, acquire_lock, background_options, own_windows_process_tree,
    read_announcement, secret_service, state_directory, windows_secret, write_atomic,
)

ROOT = Path(__file__).resolve().parent
STATE = state_directory()
MCP_PORT = 8790
METRICS_PORT = 20247
START_TIMEOUT = 45
TUNNEL_SERVICE = "Perplexity Codex Connector - Tunnel"
MCP_SERVICE = "Perplexity Codex Connector - MCP"
EFFORTS = ("default", "none", "minimal", "low", "medium", "high", "xhigh", "max")
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def ensure_private_directory():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    details = STATE.lstat()
    if sys.platform == "win32":
        if not stat.S_ISDIR(details.st_mode) or details.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ConnectorError(tr(
                "Use a regular directory under LocalAppData for connector state.",
                "Нужен обычный каталог состояния в LocalAppData."))
        return
    if not stat.S_ISDIR(details.st_mode) or details.st_uid != os.getuid() or details.st_mode & 0o077:
        raise ConnectorError(tr(
            f"You must own {STATE} and set its permissions to 700.",
            f"Для каталога {STATE} требуются права 700 и ваш владелец."))


def read_settings():
    source = STATE / "settings.json"
    try:
        values = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"model": "default", "reasoning": "default", "allowed": []}
    except (OSError, ValueError) as error:
        raise ConnectorError(tr(
            "Could not read the connector settings.",
            "Не удалось прочитать настройки коннектора.")) from error
    if not isinstance(values, dict):
        raise ConnectorError(tr("Invalid connector settings format.", "Неверный формат настроек коннектора."))
    model = values.get("model", "default")
    allowed = values.get("allowed", [])
    reasoning = values.get("reasoning", "default")
    if not isinstance(allowed, list) or not all(isinstance(item, str) and MODEL_ID.fullmatch(item) for item in [model, *allowed]):
        raise ConnectorError(tr("Invalid model ID in settings.", "Неверный идентификатор модели в настройках."))
    if reasoning not in EFFORTS:
        raise ConnectorError(tr("Invalid reasoning level in settings.", "Неверный уровень рассуждения в настройках."))
    return {"model": model, "reasoning": reasoning, "allowed": allowed}


def write_json(filename, value):
    write_atomic(STATE / filename, (json.dumps(value, indent=2) + "\n").encode())


def read_session_file(filename):
    try:
        return json.loads((STATE / filename).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def keychain_read(service):
    if sys.platform == "win32":
        return windows_secret(STATE, service)
    if sys.platform == "linux":
        return secret_service(service)
    found = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-a", getpass.getuser(), "-s", service, "-w"],
        stdin=subprocess.DEVNULL, capture_output=True, check=False,
    )
    return found.stdout.decode("utf-8").rstrip("\r\n") if found.returncode == 0 else None


def keychain_save(service, value):
    if sys.platform == "win32":
        windows_secret(STATE, service, value)
    elif sys.platform == "linux":
        secret_service(service, value)
    else:
        macos_save(service, value)
    if keychain_read(service) != value:
        raise ConnectorError(tr(
            f"Could not confirm that “{service}” was saved.",
            f"Не удалось подтвердить сохранение «{service}»."))


def macos_save(service, value):
    account_arg = json.dumps(getpass.getuser(), ensure_ascii=False)
    service_arg = json.dumps(service, ensure_ascii=False)
    value_arg = json.dumps(value, ensure_ascii=False)
    command = f"add-generic-password -U -a {account_arg} -s {service_arg} -w {value_arg}\n".encode("utf-8")
    if len(command) >= 4096:
        raise ConnectorError(tr(
            "This key is too long for Keychain.",
            "Ключ слишком длинный для записи в Связку ключей."))
    # The password prompt in security truncates long input. Send the command
    # over stdin so the token stays out of the system argument list.
    saved = subprocess.run(
        ["/usr/bin/security", "-i", "-q"], input=command,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if saved.returncode:
        raise ConnectorError(tr(
            f"Could not verify the Keychain entry for “{service}”.",
            f"Не удалось проверить запись «{service}» в Связке ключей."))


def valid_tunnel_token(value):
    if not value or len(value) > 4096:
        return False
    try:
        token = json.loads(base64.b64decode(value, validate=True))
        if not isinstance(token, dict) or not isinstance(token.get("a"), str) or not token["a"]:
            return False
        uuid.UUID(token.get("t", ""))
        return bool(base64.b64decode(token.get("s", ""), validate=True))
    except (ValueError, TypeError, AttributeError):
        return False


def valid_pilot_token(value):
    return bool(value and re.fullmatch(r"[0-9a-f]{64}", value))


def validate_keys(tunnel, pilot):
    if not valid_tunnel_token(tunnel):
        raise ConnectorError(tr(
            "Run setup with the Cloudflare tunnel token from Networking → Tunnels → your tunnel → Overview.",
            "В хранилище нужен Tunnel token из Networking → Tunnels → ваш туннель → Overview. Выполните setup."))
    if not valid_pilot_token(pilot):
        raise ConnectorError(tr(
            "Run setup with the current 64-character MCP API key.",
            "В хранилище нужен текущий 64-символьный API Key MCP. Выполните setup."))


def require_windows_venv():
    if not (ROOT / "bridge/.venv/Scripts/python.exe").is_file():
        raise ConnectorError(tr(
            "Create bridge/.venv as described in docs/windows.en.md.",
            "Создайте окружение bridge/.venv по инструкции docs/windows.md."))


def install_command():
    if sys.platform == "win32":
        require_windows_venv()
        bin_dir = ROOT / "bin"
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Environment", 0,
                                winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
            try:
                current, kind = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                current, kind = "", winreg.REG_EXPAND_SZ
            if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                raise ConnectorError(tr(
                    "Add the bin directory to your user Path manually.",
                    "Добавьте каталог bin в пользовательский Path вручную."))
            if not any(Path(os.path.expandvars(part.strip('"'))) == bin_dir
                       for part in current.split(";") if part):
                winreg.SetValueEx(key, "Path", 0, kind, current.rstrip(";") + (";" if current else "") + str(bin_dir))
        import ctypes
        ctypes.windll.user32.SendMessageTimeoutW(0xffff, 0x001A, 0, "Environment", 2, 2000, None)
        print(tr(
            f"Command path: {bin_dir}. Open a new terminal window.",
            f"Путь к команде: {bin_dir}. Откройте новое окно терминала."))
        return
    script = Path(__file__).resolve()
    if not os.access(script, os.X_OK):
        raise ConnectorError(tr(
            f"Run chmod u+x {script.name} and retry install.",
            f"Сделайте {script.name} исполняемым с помощью chmod u+x и повторите install."))
    bin_dir = Path.home() / ".local" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    command = bin_dir / "pplx-connector"
    try:
        command.symlink_to(script)
    except FileExistsError:
        if not command.is_symlink() or command.readlink() != script:
            raise ConnectorError(tr(
                f"{command} already exists. Free up the command name and retry install.",
                f"Путь {command} уже занят. Освободите имя команды и повторите install.")) from None
    print(tr(f"Command installed at {command}.", f"Команда установлена в {command}."))
    if not any(path and Path(path).resolve() == bin_dir.resolve() for path in os.get_exec_path()):
        profile = "~/.zshrc" if sys.platform == "darwin" else "~/.profile"
        print(tr(
            f"Add export PATH=\"$HOME/.local/bin:$PATH\" to {profile} and open a new terminal.",
            f'Добавьте в {profile} строку export PATH="$HOME/.local/bin:$PATH" и откройте новый терминал.'))


def setup(args):
    ensure_private_directory()
    settings = read_settings()
    names = [name for name in [args.default_model, *(args.allow_model or [])] if name is not None]
    if any(not MODEL_ID.fullmatch(name) for name in names):
        raise ConnectorError(tr(
            "Enter a Codex model ID such as gpt-6.2-sol.",
            "Укажите идентификатор модели Codex, например gpt-6.2-sol."))
    if args.default_model is not None:
        settings["model"] = args.default_model
    if args.default_reasoning is not None:
        settings["reasoning"] = args.default_reasoning
    if args.allow_model is not None:
        settings["allowed"] = list(dict.fromkeys(args.allow_model))

    if not args.no_store:
        if sys.platform == "win32":
            require_windows_venv()
        credentials(args)
    write_json("settings.json", settings)
    print(tr(
        f"Settings saved. Model: {settings['model']}, reasoning: {settings['reasoning']}.",
        f"Настроено. Модель: {settings['model']}, уровень рассуждения: {settings['reasoning']}."))


def credentials(args=None, prompt=False):
    items = (
        (TUNNEL_SERVICE, tr("Cloudflare tunnel token", "Tunnel token из Cloudflare"), valid_tunnel_token,
         args and (args.replace_keys or args.replace_tunnel_token)),
        (MCP_SERVICE, tr("MCP API key (64 characters)", "API Key MCP (64 символа)"), valid_pilot_token, args and args.replace_keys),
    )
    values = []
    for service, label, valid, replace in items:
        value = None if replace or prompt else keychain_read(service)
        if not valid(value):
            if args is None and not prompt:
                raise ConnectorError(tr(
                    "Run setup or use start --prompt.",
                    "Выполните setup или используйте start --prompt."))
            if not sys.stdin.isatty():
                raise ConnectorError(tr(
                    "Hidden key entry requires an interactive terminal.",
                    "Для скрытого ввода ключей нужен интерактивный терминал."))
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    value = getpass.getpass(tr(f"Paste the {label}: ", f"Вставьте {label}: ")).strip()
            except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
                raise ConnectorError(tr(
                    "Hidden key entry was cancelled or is unavailable.",
                    "Скрытый ввод ключа отменён или недоступен.")) from None
            if not valid(value):
                raise ConnectorError(tr(
                    f"Invalid format. Enter the complete {label}.",
                    f"Некорректный формат. Введите {label} целиком."))
            if not prompt:
                keychain_save(service, value)
        values.append(value)
    validate_keys(*values)
    return values


def http_status(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.4)
    try:
        connection.request("GET", path)
        return connection.getresponse().status
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def require_available_ports():
    for port in (MCP_PORT, METRICS_PORT):
        with socket.socket() as test:
            test.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if sys.platform == "win32" else socket.SO_REUSEADDR, 1)
            try:
                test.bind(("127.0.0.1", port))
            except OSError as error:
                raise ConnectorError(tr(
                    f"Port {port} is in use or unavailable. Stop any manually started service using this port.",
                    f"Порт {port} занят или недоступен. Если на нём открыт ручной запуск, остановите его.")) from error


def supervisor_active():
    if not STATE.exists():
        return False
    ensure_private_directory()
    try:
        with (STATE / "supervisor.lock").open("r+b" if sys.platform == "win32" else "rb") as lock:
            acquire_lock(lock)
            return False
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True


def bridge_paths():
    existing = Path.home() / "pplx-codex-bridge"
    bridge_dir = ROOT / "bridge"
    bases = (bridge_dir, existing) if sys.platform == "darwin" else (bridge_dir,)
    relative = ".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python"
    python = next((base / relative for base in bases if (base / relative).is_file()), None)
    auth = next((base / "codex-home" for base in bases
                 if (base / "codex-home").is_dir()), None)
    return python, auth


def update(version):
    ensure_private_directory()
    with (STATE / "supervisor.lock").open("a+b") as lock:
        try:
            acquire_lock(lock)
        except BlockingIOError as error:
            raise ConnectorError(tr(
                "Wait for the update to finish or run pplx-connector stop.",
                "Дождитесь окончания обновления или выполните pplx-connector stop.")) from error
        python, _ = bridge_paths()
        updates.update(ROOT, python, version)


def commands(settings):
    bridge_dir = ROOT / "bridge"
    python, auth = bridge_paths()
    tunnel = executable("cloudflared")
    if python is None or auth is None or not tunnel or not executable("codex"):
        raise ConnectorError(tr(
            "Check Codex, cloudflared, bridge/.venv and your Codex login in bridge/codex-home.",
            "Проверьте установку Codex, cloudflared, bridge/.venv и авторизацию в bridge/codex-home."))
    mcp = [str(python), "-B", str(bridge_dir / "pplx_codex_text_bridge.py"), "--lang", i18n.language, "--codex-home", str(auth),
           "--default-model", settings["model"], "--default-reasoning", settings["reasoning"]]
    for model in settings["allowed"]:
        mcp.extend(("--allow-model", model))
    return {
        "MCP": mcp,
        "cloudflared": [tunnel, "tunnel", "--protocol", "quic", "--metrics", f"127.0.0.1:{METRICS_PORT}", "run"],
    }


def stop_children(processes):
    for process in processes:
        if process.poll() is None:
            with suppress(ProcessLookupError):
                if sys.platform == "win32":
                    process.terminate()
                else:
                    os.killpg(process.pid, signal.SIGTERM)
    deadline = time.monotonic() + 5
    for process in processes:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                if sys.platform == "win32":
                    process.kill()
                else:
                    os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=2)


def announce(ok, message):
    print(json.dumps({"ok": ok, "message": message}), flush=True)


def supervise():
    payload = json.load(sys.stdin)
    settings = payload["settings"]
    programs = commands(settings)
    ensure_private_directory()
    shutdown = False
    announced = False
    session_id = uuid.uuid4().hex
    health = {"id": session_id, "state": "starting", "model": settings["model"],
              "reasoning": settings["reasoning"]}

    def request_shutdown(_signal, _frame):
        nonlocal shutdown
        shutdown = True

    signals = [signal.SIGTERM, signal.SIGINT]
    if sys.platform != "win32":
        signals.append(signal.SIGHUP)
    for action in signals:
        signal.signal(action, request_shutdown)

    with (STATE / "supervisor.lock").open("a+b") as lock:
        try:
            acquire_lock(lock)
        except BlockingIOError as error:
            raise ConnectorError(tr(
                "The connector is already running or starting.",
                "Коннектор уже запущен или запускается.")) from error

        require_available_ports()
        write_json("status.json", health)
        processes = {}
        try:
            base_env = child_environment()
            for name, env_key, key in (("MCP", "PILOT_TOKEN", "pilot"), ("cloudflared", "TUNNEL_TOKEN", "tunnel")):
                processes[name] = subprocess.Popen(
                    programs[name], env={**base_env, env_key: payload[key]}, cwd=ROOT, **background_options(),
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            del payload

            deadline = time.monotonic() + START_TIMEOUT
            probe_at = 0
            while not shutdown:
                if read_session_file("stop.json").get("id") == session_id:
                    break
                for name, process in processes.items():
                    if process.poll() is not None:
                        raise ConnectorError(tr(
                            f"{name} exited with code {process.returncode}.",
                            f"{name} завершился с кодом {process.returncode}."))
                now = time.monotonic()
                if now >= probe_at:
                    probe_at = now + 1
                    previous = health.copy()
                    health["tunnel"] = http_status(METRICS_PORT, "/ready") == 200
                    health["mcp"] = http_status(MCP_PORT, "/mcp") == 401
                    if health["tunnel"] and health["mcp"]:
                        health["state"] = "ready"
                    elif announced:
                        health["state"] = "degraded"
                    elif now >= deadline:
                        pending = ", ".join(name for name, key in (("QUIC", "tunnel"), ("MCP", "mcp")) if not health[key])
                        raise ConnectorError(tr(
                            f"Timed out waiting for {pending}.",
                            f"Не дождался готовности: {pending}."))
                    if health != previous:
                        write_json("status.json", health)
                    if health["state"] == "ready" and not announced:
                        announce(True, tr("Connector started. QUIC and MCP are ready.", "Коннектор включён: QUIC и MCP готовы."))
                        announced = True
                time.sleep(0.2)

            if not announced:
                announce(False, tr("Startup cancelled.", "Запуск остановлен."))
        except ConnectorError as error:
            if not announced:
                announce(False, str(error))
            return 1
        finally:
            health["state"] = "stopping"
            try:
                write_json("status.json", health)
            finally:
                try:
                    stop_children(list(processes.values()))
                finally:
                    (STATE / "status.json").unlink(missing_ok=True)
                    (STATE / "stop.json").unlink(missing_ok=True)
    return 0


def start(prompt=False):
    ensure_private_directory()
    if supervisor_active():
        raise ConnectorError(tr(
            "The connector is already running or starting. Run status.",
            "Коннектор уже работает или запускается. Выполните status."))
    require_available_ports()
    settings = read_settings()
    commands(settings)
    tunnel, pilot = credentials(prompt=prompt)
    process = subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).resolve()), "_supervise", "--lang", i18n.language], **background_options(),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        with process.stdin as input_stream:
            input_stream.write(json.dumps({"settings": settings, "tunnel": tunnel, "pilot": pilot}).encode("utf-8"))
        with process.stdout:
            reply = read_announcement(process, START_TIMEOUT + 6)
        if not reply:
            raise ConnectorError(tr(
                "The background session exited during startup.",
                "Фоновая сессия завершилась во время запуска."))
        result = json.loads(reply)
    except KeyboardInterrupt:
        process.terminate()
        raise ConnectorError(tr("Startup interrupted.", "Запуск прерван.")) from None
    if not result["ok"]:
        raise ConnectorError(result["message"])
    print(result["message"])


def status():
    if not supervisor_active():
        print(tr("Connector is off.", "Коннектор выключен."))
        return
    current = read_session_file("status.json")
    if not current:
        print(tr("Connector is starting.", "Коннектор запускается."))
        return
    labels = {
        "starting": tr("Starting", "Запускается"),
        "ready": tr("Running", "Работает"),
        "degraded": tr("Connection degraded", "Часть соединения недоступна"),
        "stopping": tr("Stopping", "Останавливается"),
    }
    print(tr(
        f"{labels[current['state']]}. Model: {current['model']}, reasoning: {current['reasoning']}.",
        f"{labels[current['state']]}. Модель: {current['model']}, уровень рассуждения: {current['reasoning']}."))


def stop():
    if not supervisor_active():
        print(tr("Connector is already off.", "Коннектор уже выключен."))
        return
    requested = None
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if not supervisor_active():
            print(tr("Tunnel and MCP stopped.", "Туннель и MCP остановлены."))
            return
        identifier = read_session_file("status.json").get("id")
        if requested is None and identifier:
            write_json("stop.json", {"id": identifier})
            requested = identifier
        elif requested is not None and identifier and identifier != requested:
            print(tr("The previous session stopped.", "Предыдущая сессия остановлена."))
            return
        time.sleep(0.15)
    raise ConnectorError(tr(
        "Shutdown is still in progress. Run status.",
        "Остановка ещё не завершилась. Выполните status."))


def language(preference):
    if preference is not None:
        ensure_private_directory()
        write_atomic(STATE / "language", (preference + "\n").encode("ascii"))
        i18n.select(preference)
    mode = preference or i18n.saved_language(STATE)
    label = tr("English", "английский") if i18n.language == "en" else tr("Russian", "русский")
    print(tr(f"Interface language: {label}. Saved setting: {mode}.",
             f"Язык интерфейса: {label}. Сохранённый режим: {mode}."))


def build_parser():
    def examples(*commands):
        return "\n".join("  pplx-connector " + command for command in commands)

    guide = tr(f"Full guide: {ROOT / 'docs/cli.en.md'}", f"Справочник: {ROOT / 'docs/cli.md'}")
    parser = argparse.ArgumentParser(
        prog="pplx-connector", formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False,
        description=tr(__doc__, "Управление коннектором Perplexity → Codex на macOS, Linux и Windows."),
        epilog=examples("setup --help", "start --prompt", "status", "stop", "--check-updates", "update") + "\n\n" + guide,
    )
    i18n.add_language_flag(parser)
    queries = parser.add_mutually_exclusive_group()
    queries.add_argument("--version", dest="query", action="store_const", const="version",
                         help=tr("Show the installed version offline.", "Показать установленную версию без сети."))
    queries.add_argument("--check-updates", "--check-versions", dest="query", action="store_const", const="versions",
                         help=tr("List stable releases and changes on GitHub.",
                                 "Показать стабильные версии на GitHub и список изменений."))
    subcommands = parser.add_subparsers(dest="action", title=tr("commands", "команды"))

    def command(name, summary, *sample):
        return subcommands.add_parser(
            name, help=summary, description=summary, allow_abbrev=False,
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog=examples(*sample) + "\n\n" + guide,
        )

    command("install", tr("Make the command available from any folder.",
                          "Сделать команду доступной из любой папки."), "install")
    preference = command("language", tr("Show or change the interface language.",
                                        "Показать или изменить язык интерфейса."),
                         "language", "language en", "language ru", "language auto")
    preference.add_argument("preference", nargs="?", choices=i18n.LANGUAGES, help=tr(
        "Use English (en), Russian (ru), or follow the system language (auto).",
        "Английский (en), русский (ru) или язык системы (auto)."))
    upgrade = command("update", tr("Install the latest stable release or switch to a specific version.",
                                    "Установить последнюю стабильную или выбранную версию."),
                      "update", "update X.Y.Z")
    upgrade.add_argument("version", nargs="?", metavar=tr("VERSION", "ВЕРСИЯ"), help=tr(
        "Stable release tag (X.Y.Z or vX.Y.Z). See --check-versions.",
        "Номер стабильного релиза (X.Y.Z или vX.Y.Z). Список доступен через --check-versions."))
    configure = command(
        "setup", tr("Save credentials and preferences for the next start.",
                    "Настроить ключи и параметры для следующего запуска."),
        "setup", "setup --no-store --default-reasoning medium",
        "setup --default-model MODEL_A --allow-model MODEL_B --allow-model MODEL_C",
    )
    configure.add_argument("--default-model", metavar=tr("MODEL", "МОДЕЛЬ"), help=tr(
        "Model for calls without an override. Use default to let Codex choose.",
        "Модель для запросов без явного выбора. Значение default возвращает выбор Codex."))
    configure.add_argument("--default-reasoning", choices=EFFORTS, metavar=tr("LEVEL", "УРОВЕНЬ"), help=tr(
        "Reasoning effort. Supported levels depend on the model.",
        "Уровень рассуждения. Доступные уровни зависят от модели.") + " " + ", ".join(EFFORTS))
    configure.add_argument("--allow-model", action="append", metavar=tr("MODEL", "МОДЕЛЬ"), help=tr(
        "Replace the extra model list. Repeat this flag for each model to keep.",
        "Заменить список дополнительных моделей. Повторите флаг для каждой нужной модели."))
    change_keys = configure.add_mutually_exclusive_group()
    change_keys.add_argument("--replace-keys", action="store_true", help=tr(
        "Prompt for both the tunnel token and MCP API key again.",
        "Заново запросить токен туннеля и API-ключ MCP."))
    change_keys.add_argument("--replace-tunnel-token", action="store_true", help=tr(
        "Replace the tunnel token and keep a valid saved MCP key.",
        "Заменить токен туннеля, сохранив действующий ключ MCP."))
    change_keys.add_argument("--no-store", action="store_true", help=tr(
        "Save preferences without reading or writing credentials.",
        "Сохранить настройки без чтения и записи ключей."))
    launch = command("start", tr("Start the MCP bridge and QUIC tunnel in the background.",
                                 "Запустить MCP-сервер и туннель QUIC в фоне."), "start", "start --prompt")
    launch.add_argument("--prompt", action="store_true", help=tr(
        "Enter both keys for this session only. Saved keys stay untouched.",
        "Ввести оба ключа только для этой сессии. Сохранённые ключи останутся без изменений."))
    command("status", tr("Show local readiness and active session settings.",
                         "Показать локальное состояние и параметры активной сессии."), "status")
    command("stop", tr("Stop the managed bridge and tunnel. Saved settings are retained.",
                       "Остановить управляемые сервер и туннель. Настройки сохранятся."), "stop")
    return parser


def main():
    if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.umask(0o077)
    with i18n.cli_language(STATE) as argv:
        return dispatch(argv)


def dispatch(argv):
    if argv == ["_supervise"]:
        # This entry point receives credentials over an anonymous pipe from start.
        try:
            # Keep the Windows job alive across the entire supervision loop.
            if sys.platform == "win32":
                global _windows_job
                _windows_job = own_windows_process_tree()
            return supervise()
        except ConnectorError as error:
            announce(False, str(error))
            return 1
    parser = build_parser()
    args = parser.parse_args(argv)
    if bool(args.query) == bool(args.action):
        parser.error(tr(
            "Specify one command or one query flag. See pplx-connector --help.",
            "Укажите одну команду или один флаг проверки. См. pplx-connector --help."))
    if sys.platform not in ("darwin", "linux", "win32"):
        parser.exit(1, tr(
            "Supported platforms are macOS, Linux and Windows.\n",
            "Поддерживаются macOS, Linux и Windows.\n"))
    try:
        if args.query == "version":
            updates.show_version(ROOT)
        elif args.query == "versions":
            updates.show_releases(ROOT)
        elif args.action == "language":
            language(args.preference)
        elif args.action == "update":
            update(args.version)
        elif args.action == "setup":
            setup(args)
        elif args.action == "start":
            start(args.prompt)
        else:
            {"install": install_command, "status": status, "stop": stop}[args.action]()
    except ConnectorError as error:
        parser.exit(1, f"{error}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, tr(
            f"Could not run {args.action or args.query}: {type(error).__name__}.\n",
            f"Не удалось выполнить {args.action or args.query}: {type(error).__name__}.\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
