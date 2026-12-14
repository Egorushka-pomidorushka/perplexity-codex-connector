"""Platform-specific pieces of the local session supervisor."""
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


if __package__:
    from .i18n import tr
else:
    from i18n import tr


class ConnectorError(Exception):
    pass


def state_directory():
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "pplx-codex"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/pplx-codex"
    state = Path(os.environ.get("XDG_STATE_HOME", ""))
    return (state if state.is_absolute() else Path.home() / ".local/state") / "pplx-codex"


def write_atomic(target, data):
    # Windows requires closing the temporary handle before rename. A concurrent
    # status reader can hold its destination open for a few milliseconds.
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
        except BaseException:
            handle.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        for attempt in range(10):
            try:
                os.replace(temp, target)
                return
            except PermissionError:
                if sys.platform != "win32" or attempt == 9:
                    raise
                time.sleep(0.02)
    finally:
        temp.unlink(missing_ok=True)


def secret_service(service, value=None):
    """Use the desktop Secret Service, never an unencrypted file fallback."""
    args = ["secret-tool"]
    if value is None:
        args.append("lookup")
    else:
        args.extend(["store", "--label=" + service])
    args.extend(["application", "pplx-codex", "service", service])
    try:
        result = subprocess.run(args, input=(value or "").encode(), capture_output=True,
                                timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ConnectorError(tr(
            "Install secret-tool and unlock Secret Service or use start --prompt.",
            "Нужны secret-tool и разблокированное хранилище Secret Service. "
            "Без сохранения ключей используйте start --prompt.")) from exc
    if result.returncode:
        if value is None and result.returncode == 1 and not result.stderr.strip():
            return None
        raise ConnectorError(tr(
            "Secret Service is unavailable. Unlock the keyring or use start --prompt.",
            "Secret Service недоступен. Разблокируйте хранилище или используйте start --prompt."))
    if value is None:
        return result.stdout.decode().rstrip("\r\n")


def windows_secret(state, service, value=None):
    """Use DPAPI with the current Windows user, never machine-wide protection."""
    import win32crypt
    import pywintypes
    target = state / (service.rsplit(" ", 1)[-1] + ".dpapi")
    try:
        if value is None:
            if not target.exists():
                return None
            return win32crypt.CryptUnprotectData(target.read_bytes(), service.encode(), None, None, 1)[1].decode()
        protected = win32crypt.CryptProtectData(value.encode(), service, service.encode(), None, None, 1)
        write_atomic(target, protected)
    except pywintypes.error as exc:
        raise ConnectorError(tr(
            "Windows DPAPI error. Check your account or run setup --replace-keys.",
            "Ошибка Windows DPAPI. Проверьте учетную запись или выполните setup --replace-keys.")) from exc


def acquire_lock(handle):
    if sys.platform == "win32":
        import msvcrt
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except PermissionError as exc:
            raise BlockingIOError from exc
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def background_options():
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def own_windows_process_tree():
    """Only called in the dedicated supervisor. Children inherit its job."""
    import win32api
    import win32job
    job = win32job.CreateJobObject(None, "pplx-codex-" + uuid.uuid4().hex)
    kind = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, kind)
    limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, kind, limits)
    win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
    return job


def read_announcement(process, timeout):
    pipe = process.stdout
    if sys.platform == "win32":
        import msvcrt
        import win32pipe
        import pywintypes
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if win32pipe.PeekNamedPipe(msvcrt.get_osfhandle(pipe.fileno()), 0)[1]:
                    return pipe.readline(4096)
            except pywintypes.error:
                return b""
            if process.poll() is not None:
                return pipe.readline(4096)
            time.sleep(0.05)
    else:
        import select
        if select.select([pipe], [], [], timeout)[0]:
            return pipe.readline(4096)
    process.terminate()
    raise ConnectorError(tr("Timed out waiting for the background session.", "Не дождался ответа фоновой сессии."))
