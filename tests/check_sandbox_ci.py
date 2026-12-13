"""Run the actual Codex sandbox probe without a login or network requests to OpenAI."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
    root = Path(tmp)
    home = root / "profile"
    home.mkdir(mode=0o700)
    env = dict(os.environ, CODEX_HOME=str(home), PPLX_CI_SANDBOX_CHECK="1",
               PATH=str(Path("node_modules/.bin").resolve()) + os.pathsep + os.environ["PATH"])
    subprocess.run([sys.executable, "bridge/pplx_codex_text_bridge.py", "--codex-home",
                    str(home), "--check-sandbox"], env=env, check=True)
