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
        return shutil.which(name)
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
