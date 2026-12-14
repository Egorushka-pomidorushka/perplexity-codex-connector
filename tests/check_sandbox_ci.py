"""Run the actual Codex sandbox probe without a login or network requests to OpenAI."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class NativeSandboxTest(unittest.TestCase):
    def test_native_sandbox(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:
            root = Path(tmp)
            home = root / "profile"
            home.mkdir(mode=0o700)
            env = dict(os.environ, CODEX_HOME=str(home),
                       PATH=str(Path("node_modules/.bin").resolve()) + os.pathsep + os.environ["PATH"])
            result = subprocess.run([sys.executable, "bridge/pplx_codex_text_bridge.py", "--codex-home",
                            str(home), "--check-sandbox", "--lang", "en"], env=env, capture_output=True)
            if sys.platform == "win32" and b"MXC unavailable." in result.stderr:
                self.assertEqual(result.returncode, 1)
                print("::warning::This Windows runner lacks MXC. Verified refusal to start only.")
                self.skipTest("Windows MXC is unavailable on this runner")
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
