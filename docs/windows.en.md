# Install on Windows

**English** · [Русский](windows.md) · [README](../README.md)

## 1. Choose a runtime

- **Windows 11 with MXC**. Use native PowerShell below. Microsoft Execution Containers availability depends on your build and device policy. Run the compatibility check before setup.
- **Windows 10 or Windows 11 without MXC**. Use [WSL 2 and Linux](linux.en.md). If necessary run `wsl --install -d Ubuntu` in an administrator PowerShell window, restart, open Ubuntu and create a user. Verify version 2 with `wsl -l -v` in PowerShell. Install all components, including cloudflared, inside Ubuntu.

[MXC requirements](https://learn.chatgpt.com/docs/windows/windows-sandbox) · [Install WSL](https://learn.microsoft.com/windows/wsl/install)

## 2. Prepare native PowerShell

Install [Git](https://git-scm.com/downloads/win), [Python 3.11+](https://www.python.org/downloads/windows/) with the `py` launcher, [Node.js LTS](https://nodejs.org/) and [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). For a standalone binary, rename it to `cloudflared.exe` and put its permanent folder on your user Path. Open a fresh, non-administrator PowerShell window.

```powershell
py -3 --version
git --version
cloudflared.exe --version
npm.cmd install -g @openai/codex@0.177.3
codex.cmd --version
```

## 3. Test isolation

Pick a local folder outside OneDrive or other synced locations. The login command creates a dedicated profile. If you already have the project, enter its folder and begin at `py -3 -m venv`.

```powershell
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
py -3 -m venv bridge\.venv
.\bridge\.venv\Scripts\python.exe -m pip install -r bridge\requirements.txt
$env:CODEX_HOME = Join-Path $PWD 'bridge\codex-home'
codex.cmd login
.\bridge\.venv\Scripts\python.exe bridge\pplx_codex_text_bridge.py --codex-home "$env:CODEX_HOME" --check-sandbox
```

Wait for “Проверка изоляции Codex пройдена” (isolation check passed). If MXC is unavailable, use [WSL 2](linux.en.md). Do not grant the profile general read access to your drives.

## 4. Install the command

```powershell
.\bridge\.venv\Scripts\python.exe pplx_connector.py install
```

This adds the project's `bin` folder to your user Path. Close PowerShell, open a fresh window and try `pplx-connector status`. If the Path hasn't refreshed, run `.\bin\pplx-connector.cmd status` from the project root. Return to the project folder for Worker setup.

Windows DPAPI encrypts keys for your account in `%LOCALAPPDATA%\pplx-codex`. Use `start --prompt` for session-only keys. Keep the checkout in place.

**Next** · [Follow the Cloudflare and Perplexity walkthrough](cloudflare.en.md). Start at step 1. If your Worker and Access are already configured, continue at step 6 with your existing keys.
