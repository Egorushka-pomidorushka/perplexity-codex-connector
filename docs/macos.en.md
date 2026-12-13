# Install on macOS

**English** · [Русский](macos.md) · [README](../README.md)

## 1. Prepare your Mac

Install Git, Python 3.11+, [Node.js LTS with npm](https://nodejs.org/), [Codex CLI](https://learn.chatgpt.com/docs/cli) and [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). With Homebrew, use `brew install cloudflared`. Check versions in Terminal.

```sh
git --version
python3 --version
node --version
cloudflared --version
codex --version
```

If Codex is missing, install the tested version with `npm install -g @openai/codex@0.177.3`.

## 2. Create a separate profile and verify isolation

If already in the project directory, begin with `python3 -m venv`. Sign into Codex when your browser opens.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

Look for “Проверка изоляции Codex пройдена” (isolation check passed). If you see `sandbox_apply`, retry in the regular macOS Terminal app. Nested sandboxing can block the check. [Codex permissions](https://learn.chatgpt.com/docs/permissions)

## 3. Install the command

```sh
./pplx_connector.py install
export PATH="$HOME/.local/bin:$PATH"
pplx-connector status
```

If prompted, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` for new windows. Keep the checkout in place. Credentials are stored in macOS Keychain. Existing pilot installs can still use `.venv` and `codex-home` in `~/pplx-codex-bridge`. The launcher prefers each item in `bridge/` when present.

**Next** · [Follow the Cloudflare and Perplexity walkthrough](cloudflare.en.md). Start at step 1. If your Worker and Access are already configured, continue at step 6 with your existing keys.
