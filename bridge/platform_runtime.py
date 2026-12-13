"""Process environment and executable selection shared by the CLI and bridge."""
import os
import shutil
import sys
from pathlib import Path


def child_environment():
    names = ("HOME", "USER", "LOGNAME", "PATH", "LANG", "LC_CTYPE", "LC_ALL", "TMPDIR")
    if sys.platform == "win32":
        names += ("SYSTEMROOT", "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                  "TEMP", "TMP", "COMSPEC", "PATHEXT", "PROGRAMDATA", "PROGRAMFILES",
                  "PROGRAMFILES(X86)", "HOMEDRIVE", "HOMEPATH", "PROCESSOR_ARCHITECTURE",
                  "USERNAME", "USERDOMAIN")
    return {name: os.environ[name] for name in names if name in os.environ}


def executable(name):
    if sys.platform != "win32":
        command = shutil.which(name)
        if sys.platform == "linux" and name == "codex" and command:
            # bwrap must re-execute the native CLI after entering the sandbox.
            import platform
            path = Path(command).resolve()
            if path.name == "codex.js":
                machine = platform.machine()
                arch = {"x86_64": "x64", "aarch64": "arm64"}.get(machine)
                for vendor in (path.parents[1] / "node_modules/@openai", path.parents[2]):
                    binary = vendor / f"codex-linux-{arch}/vendor/{machine}-unknown-linux-musl/bin/codex"
                    if binary.is_file():
                        return str(binary.resolve())
            return str(path)
        return command
    # Never run a shell shim with CLI arguments. Resolve npm's packaged binary.
    for directory in os.get_exec_path():
        base = Path(directory.strip('"'))
        if not base.is_absolute():
            continue
        direct = base / (name + ".exe")
        if direct.is_file():
            return str(direct)
        if name == "codex" and (base / "codex.cmd").is_file():
            packages = base.parent if base.name == ".bin" else base / "node_modules"
            root = packages / "@openai" / "codex"
            for vendor in (root / "node_modules/@openai", packages / "@openai"):
                for binary in vendor.glob("codex-win32-*/vendor/*-pc-windows-msvc/bin/codex.exe"):
                    if binary.is_file():
                        return str(binary)
    return None
