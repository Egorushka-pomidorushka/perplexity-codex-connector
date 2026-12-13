# Install on Linux / WSL 2

**English** · [Русский](linux.md) · [README](../README.md)

## 1. Prepare Linux

On Windows first install [WSL 2](windows.en.md) and open Ubuntu. Run all commands and installers inside Linux. Keep the checkout in the Linux home directory outside `/mnt/c`. Keep the distribution running throughout the session.

Install [Node.js LTS and npm](https://nodejs.org/) and [cloudflared for Linux](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). Choose your distribution and architecture. The connector manages the tunnel process. Below are Ubuntu and Debian commands. Use equivalent packages elsewhere. Check for Python 3.11 or newer.

```sh
sudo apt update
sudo apt install git python3 python3-venv bubblewrap libsecret-tools nano
python3 --version
node --version
cloudflared --version
npm install -g @openai/codex@0.177.3
codex --version
cd ~
```

If npm cannot write to its global directory, use a per-user Node.js installation. Run the connector as your normal user.

## 2. Create a profile and check isolation

If already in the project directory, start at `python3 -m venv`. Complete Codex login in your browser. On a headless machine check whether `codex login --device-auth` is available for your account.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

If the check fails, stop and check for bubblewrap and permission to use unprivileged user namespaces. Containers and managed environments may restrict them. Keep system protections in place.

## 3. Install the command

```sh
./pplx_connector.py install
export PATH="$HOME/.local/bin:$PATH"
pplx-connector status
```

For future sessions add `export PATH="$HOME/.local/bin:$PATH"` to `~/.profile` or your shell startup file. The command links to this checkout, so keep it in place.

**Credentials.** On desktop Linux, install `secret-tool` and unlock your Secret Service provider, such as GNOME Keyring. Preferences live in `$XDG_STATE_HOME/pplx-codex` or `~/.local/state/pplx-codex`. In WSL or on a server without a keyring, use `pplx-connector start --prompt` each time. To update the model without touching credentials, run `pplx-connector setup --no-store --default-model MODEL_ID`.

**Next** · [Follow the Cloudflare and Perplexity walkthrough](cloudflare.en.md). Start at step 1. If your Worker and Access are already configured, continue at step 6 with your existing keys.
