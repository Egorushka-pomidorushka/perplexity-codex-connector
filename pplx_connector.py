#!/usr/bin/env python3
"""Start and stop the Perplexity → Codex connector on macOS."""

import argparse
import base64
import fcntl
import getpass
import http.client
import json
import os
import re
import select
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import uuid
import warnings
from contextlib import suppress
from pathlib import Path


ROOT = Path(__file__).resolve().parent
STATE = Path.home() / "Library" / "Application Support" / "pplx-codex"
MCP_PORT = 8790
METRICS_PORT = 20247
START_TIMEOUT = 45
TUNNEL_SERVICE = "Perplexity Codex Connector - Tunnel"
MCP_SERVICE = "Perplexity Codex Connector - MCP"
EFFORTS = ("default", "none", "minimal", "low", "medium", "high", "xhigh", "max")
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class ConnectorError(Exception):
    pass


def ensure_private_directory():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    details = STATE.lstat()
    if not stat.S_ISDIR(details.st_mode) or details.st_uid != os.getuid() or details.st_mode & 0o077:
        raise ConnectorError(f"Для каталога {STATE} требуются права 700 и ваш владелец.")


def read_settings():
    source = STATE / "settings.json"
    try:
        values = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"model": "default", "reasoning": "default", "allowed": []}
    except (OSError, ValueError) as error:
        raise ConnectorError("Не удалось прочитать настройки коннектора.") from error
    if not isinstance(values, dict):
        raise ConnectorError("Неверный формат настроек коннектора.")
    model = values.get("model", "default")
    allowed = values.get("allowed", [])
    reasoning = values.get("reasoning", "default")
    if not isinstance(allowed, list) or not all(isinstance(item, str) and MODEL_ID.fullmatch(item) for item in [model, *allowed]):
        raise ConnectorError("Неверный идентификатор модели в настройках.")
    if reasoning not in EFFORTS:
        raise ConnectorError("Неверный уровень reasoning в настройках.")
    return {"model": model, "reasoning": reasoning, "allowed": allowed}


def write_json(filename, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE, delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(value, output, indent=2)
            output.write("\n")
            output.flush()
            os.replace(temporary, STATE / filename)
        finally:
            temporary.unlink(missing_ok=True)


def read_session_file(filename):
    try:
        return json.loads((STATE / filename).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def keychain_read(service):
    found = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-a", getpass.getuser(), "-s", service, "-w"],
        stdin=subprocess.DEVNULL, capture_output=True, check=False,
    )
    return found.stdout.decode("utf-8").rstrip("\r\n") if found.returncode == 0 else None


def keychain_save(service, value):
    account_arg = json.dumps(getpass.getuser(), ensure_ascii=False)
    service_arg = json.dumps(service, ensure_ascii=False)
    value_arg = json.dumps(value, ensure_ascii=False)
    command = f"add-generic-password -U -a {account_arg} -s {service_arg} -w {value_arg}\n".encode("utf-8")
    if len(command) >= 4096:
        raise ConnectorError("Ключ слишком длинный для записи в Связку ключей.")
    # The password prompt in security truncates long input. Send the command
    # over stdin so the token stays out of the system argument list.
    saved = subprocess.run(
        ["/usr/bin/security", "-i", "-q"], input=command,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if saved.returncode or keychain_read(service) != value:
        raise ConnectorError(f"Не удалось проверить запись «{service}» в Связке ключей.")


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
        raise ConnectorError("В Связке ключей нужен Tunnel token из Networking → Tunnels → ваш туннель → Overview. Выполните setup.")
    if not valid_pilot_token(pilot):
        raise ConnectorError("В Связке ключей нужен текущий 64-символьный API Key MCP. Выполните setup.")


def install_command():
    script = Path(__file__).resolve()
    if not os.access(script, os.X_OK):
        raise ConnectorError(f"Сделайте {script.name} исполняемым с помощью chmod u+x и повторите install.")
    bin_dir = Path.home() / ".local" / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    command = bin_dir / "pplx-connector"
    try:
        command.symlink_to(script)
    except FileExistsError:
        if not command.is_symlink() or command.readlink() != script:
            raise ConnectorError(f"Путь {command} уже занят. Освободите имя команды и повторите install.") from None
    print(f"Команда установлена в {command}.")
    if not any(path and Path(path).resolve() == bin_dir.resolve() for path in os.get_exec_path()):
        print('Добавьте в ~/.zshrc строку export PATH="$HOME/.local/bin:$PATH" и откройте новое окно Терминала.')


def setup(args):
    ensure_private_directory()
    settings = read_settings()
    names = [name for name in [args.default_model, *(args.allow_model or [])] if name is not None]
    if any(not MODEL_ID.fullmatch(name) for name in names):
        raise ConnectorError("Укажите идентификатор модели Codex, например gpt-6.2-sol.")
    if args.default_model is not None:
        settings["model"] = args.default_model
    if args.default_reasoning is not None:
        settings["reasoning"] = args.default_reasoning
    if args.allow_model is not None:
        settings["allowed"] = list(dict.fromkeys(args.allow_model))

    items = (
        (TUNNEL_SERVICE, "Tunnel token из Networking → Tunnels → ваш туннель → Overview", valid_tunnel_token,
         args.replace_keys or args.replace_tunnel_token),
        (MCP_SERVICE, "API Key из Perplexity", valid_pilot_token, args.replace_keys),
    )
    for service, label, valid, replace in items:
        if not replace and valid(keychain_read(service)):
            continue
        if not sys.stdin.isatty():
            raise ConnectorError("Откройте Терминал macOS для скрытого ввода ключей.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                value = getpass.getpass(f"Вставьте {label}: ").strip()
        except getpass.GetPassWarning:
            raise ConnectorError("Для скрытого ввода ключа откройте Терминал macOS.") from None
        except (EOFError, KeyboardInterrupt):
            raise ConnectorError("Ввод ключа отменён.") from None
        if not valid(value):
            raise ConnectorError(f"Некорректный формат. Введите {label} целиком.")
        keychain_save(service, value)

    validate_keys(keychain_read(TUNNEL_SERVICE), keychain_read(MCP_SERVICE))
    write_json("settings.json", settings)
    print(f"Настроено. Модель: {settings['model']}, reasoning: {settings['reasoning']}.")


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
            test.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                test.bind(("127.0.0.1", port))
            except OSError as error:
                raise ConnectorError(f"Порт {port} занят или недоступен. Если на нём открыт ручной запуск, остановите его.") from error


def supervisor_active():
    if not STATE.exists():
        return False
    ensure_private_directory()
    try:
        with (STATE / "supervisor.lock").open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return False
    except FileNotFoundError:
        return False
    except BlockingIOError:
        return True


def commands(settings):
    existing = Path.home() / "pplx-codex-bridge"
    bridge_dir = ROOT / "bridge"
    python = next((base / ".venv/bin/python" for base in (bridge_dir, existing)
                   if (base / ".venv/bin/python").is_file()), None)
    auth = next((base / "codex-home" for base in (bridge_dir, existing)
                 if (base / "codex-home").is_dir()), None)
    tunnel = shutil.which("cloudflared")
    if python is None or auth is None or not tunnel or not shutil.which("codex"):
        raise ConnectorError("Проверьте установку Codex, cloudflared, bridge/.venv и авторизацию в bridge/codex-home.")
    mcp = [str(python), "-B", str(bridge_dir / "pplx_codex_text_bridge.py"), "--codex-home", str(auth),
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
                os.killpg(process.pid, signal.SIGTERM)
    deadline = time.monotonic() + 5
    for process in processes:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=2)


def announce(ok, message):
    print(json.dumps({"ok": ok, "message": message}, ensure_ascii=False), flush=True)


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

    for action in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(action, request_shutdown)

    with (STATE / "supervisor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ConnectorError("Коннектор уже запущен или запускается.") from error

        require_available_ports()
        write_json("status.json", health)
        processes = {}
        try:
            env_names = ("HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR")
            base_env = {key: os.environ[key] for key in env_names if key in os.environ}
            for name, env_key, key in (("MCP", "PILOT_TOKEN", "pilot"), ("cloudflared", "TUNNEL_TOKEN", "tunnel")):
                processes[name] = subprocess.Popen(
                    programs[name], env={**base_env, env_key: payload[key]}, cwd=ROOT, start_new_session=True,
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
                        raise ConnectorError(f"{name} завершился с кодом {process.returncode}.")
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
                        raise ConnectorError(f"Не дождался готовности: {pending}.")
                    if health != previous:
                        write_json("status.json", health)
                    if health["state"] == "ready" and not announced:
                        announce(True, "Коннектор включён: QUIC и MCP готовы.")
                        announced = True
                time.sleep(0.2)

            if not announced:
                announce(False, "Запуск остановлен.")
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


def start():
    ensure_private_directory()
    if supervisor_active():
        raise ConnectorError("Коннектор уже работает или запускается. Выполните status.")
    require_available_ports()
    settings = read_settings()
    commands(settings)
    tunnel, pilot = keychain_read(TUNNEL_SERVICE), keychain_read(MCP_SERVICE)
    validate_keys(tunnel, pilot)
    process = subprocess.Popen(
        [sys.executable, "-B", str(Path(__file__).resolve()), "_supervise"], start_new_session=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        with process.stdin as input_stream:
            input_stream.write(json.dumps({"settings": settings, "tunnel": tunnel, "pilot": pilot}).encode("utf-8"))
        with process.stdout as output_stream:
            available, _, _ = select.select([output_stream], [], [], START_TIMEOUT + 6)
            if not available:
                process.terminate()
                raise ConnectorError("Не дождался ответа фоновой сессии.")
            reply = output_stream.readline(4096)
        if not reply:
            raise ConnectorError("Фоновая сессия завершилась во время запуска.")
        result = json.loads(reply)
    except KeyboardInterrupt:
        process.terminate()
        raise ConnectorError("Запуск прерван.") from None
    if not result["ok"]:
        raise ConnectorError(result["message"])
    print(result["message"])


def status():
    if not supervisor_active():
        print("Коннектор выключен.")
        return
    current = read_session_file("status.json")
    if not current:
        print("Коннектор запускается.")
        return
    labels = {"starting": "Запускается", "ready": "Работает", "degraded": "Часть соединения недоступна", "stopping": "Останавливается"}
    print(f"{labels[current['state']]}. Модель: {current['model']}, reasoning: {current['reasoning']}.")


def stop():
    if not supervisor_active():
        print("Коннектор уже выключен.")
        return
    requested = None
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if not supervisor_active():
            print("Туннель и MCP остановлены.")
            return
        identifier = read_session_file("status.json").get("id")
        if requested is None and identifier:
            write_json("stop.json", {"id": identifier})
            requested = identifier
        elif requested is not None and identifier and identifier != requested:
            print("Предыдущая сессия остановлена.")
            return
        time.sleep(0.15)
    raise ConnectorError("Остановка ещё не завершилась. Выполните status.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("install", help="Make pplx-connector available in your shell.")
    configure = subcommands.add_parser("setup", help="Save credentials and session preferences on this Mac.")
    configure.add_argument("--default-model", metavar="MODEL")
    configure.add_argument("--default-reasoning", choices=EFFORTS)
    configure.add_argument("--allow-model", action="append", metavar="MODEL")
    change_keys = configure.add_mutually_exclusive_group()
    change_keys.add_argument("--replace-keys", action="store_true", help="Prompt for both current tokens again.")
    change_keys.add_argument("--replace-tunnel-token", action="store_true", help="Replace only the token for cloudflared.")
    for action in ("start", "status", "stop"):
        subcommands.add_parser(action)
    os.umask(0o077)
    if sys.argv[1:] == ["_supervise"]:
        # This entry point receives credentials over an anonymous pipe from start.
        try:
            return supervise()
        except ConnectorError as error:
            announce(False, str(error))
            return 1
    args = parser.parse_args()
    if sys.platform != "darwin":
        parser.exit(1, "Утилита запуска предназначена для macOS.\n")
    try:
        if args.action == "setup":
            setup(args)
        else:
            {"install": install_command, "start": start, "status": status, "stop": stop}[args.action]()
    except ConnectorError as error:
        parser.exit(1, f"{error}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Не удалось выполнить {args.action}: {type(error).__name__}.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
