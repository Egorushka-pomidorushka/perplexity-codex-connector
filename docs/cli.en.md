# pplx-connector command reference

**English** · [Русский](cli.md) · [Installation](../README.md) · [Cloudflare setup](cloudflare.en.md)

Once configured, run these commands one at a time in Terminal or PowerShell.

```sh
pplx-connector start
pplx-connector status
# When you finish
pplx-connector stop
```

## Find a command

| I want to… | Run |
| --- | --- |
| List all commands | `pplx-connector --help` |
| See the flags for a command | `pplx-connector setup --help` |
| Check the installed version offline | `pplx-connector --version` |
| Browse stable releases and changes | `pplx-connector --check-updates` or `pplx-connector --check-versions` |
| Install the latest stable version | `pplx-connector update` |
| Switch to a particular version | `pplx-connector update X.Y.Z` |
| Use the command from any directory | [Install it from the project directory](#install) |
| Save both keys once | `pplx-connector setup` |
| Start with saved keys | `pplx-connector start` |
| Enter keys for one session | `pplx-connector start --prompt` |
| Check whether the connector is running | `pplx-connector status` |
| Stop the bridge and tunnel | `pplx-connector stop` |
| Change reasoning without touching keys | `pplx-connector setup --no-store --default-reasoning medium` |
| Replace the tunnel token | `pplx-connector setup --replace-tunnel-token` |
| Replace both keys | `pplx-connector setup --replace-keys` |

**Reading examples.** Type `pplx-connector`, then a command, then its flags. In `setup --default-reasoning medium`, the value is `medium`. The `--prompt` flag takes no value. Both `-h` and `--help` work with every command and make no changes.

## install

Run once from the project directory after preparing [macOS](macos.en.md), [Linux or WSL 2](linux.en.md) or [Windows](windows.en.md).

**macOS, Linux, WSL 2**

```sh
./pplx_connector.py install
```

This creates the link `~/.local/bin/pplx-connector`. If the directory is missing from `PATH`, follow the instructions printed in the terminal.

**Windows PowerShell**

```powershell
.\bridge\.venv\Scripts\python.exe pplx_connector.py install
```

This adds the project's `bin` directory to your user `Path`. Open a new PowerShell window.

Keep the checkout in place on all platforms. Run `pplx-connector status` to check the installation. “Connector is off” means the command is available and the session is off.

## language

Run `pplx-connector language` to see the effective language and saved setting. The default `auto` mode selects Russian on Russian-language systems and English everywhere else. It follows the user's interface language on macOS and Windows and the message locale on Linux and WSL (`LC_ALL`, then `LC_MESSAGES`, then `LANG`).

| Action | Command |
| --- | --- |
| Save English | `pplx-connector language en` |
| Save Russian | `pplx-connector language ru` |
| Follow the system again | `pplx-connector language auto` |
| See help in English once | `pplx-connector --lang en --help` |
| Check releases in Russian once | `pplx-connector --check-versions --lang ru` |

The `--lang` flag accepts `en`, `ru` and `auto` for one invocation, including the standalone bridge diagnostics. The `language` command saves your choice in a file named `language` beside `settings.json`. Credentials and model preferences stay unchanged. Codex still answers in the language of the question.

## update

Use a Git clone with Git 2.29 or newer. From any directory, run `pplx-connector --check-updates` or its alias `pplx-connector --check-versions`. The command fetches official release tags into a separate Git namespace and lists the changes, marking the installed and latest stable versions. It leaves project files and local tags untouched. You can check during a session. Outside a tagged release, `--version` shows the commit ID.

To install the latest stable release, run these commands in order.

```sh
pplx-connector stop
pplx-connector update
pplx-connector --version
pplx-connector start
```

To roll back or pick another release, replace the second command with `pplx-connector update X.Y.Z`. Use a listed version number with or without the `v` prefix. The selection persists until you switch again. Starting the connector never triggers an automatic update.

The command checks out the release commit in detached HEAD mode and preserves your branches. Save any edits to tracked files first. If `bridge/requirements.txt` changes, the command runs pip in the bridge virtual environment. On installation failure, it restores the previous code and attempts to reinstall the previous requirements. Saved credentials, settings and the Codex profile stay in place. This updates local project files only. Deploy the Cloudflare Worker separately.

### First upgrade from v0.1.0 or v0.2.0

These releases predate the `update` command. Upgrade to v0.3.1 once using Git. In the project directory, confirm that `origin` points to the official repository, check `git status` and save any edits. Run each step separately and stop on error.

```sh
pplx-connector stop
git fetch origin tag v0.3.1
git checkout --detach --no-overwrite-ignore refs/tags/v0.3.1
pplx-connector --version
```

If requirements changed, repeat the pip installation step in your platform guide. Your credentials remain valid. If you switch back to these older releases, save the printed Git command for returning or repeat the steps above. v0.1.0 only supports macOS.

### Publishing a version

After testing, update the [changelog](../CHANGELOG.md) and commit it with the code. Create an annotated `vX.Y.Z` tag on the tested commit. Separate English and Russian descriptions in the subject with ` | ` including spaces. A single description is shown in both languages. Replace the version and description in this example.

```sh
git tag -a vX.Y.Z -m "Added version selection | Добавлен выбор версии"
git push origin refs/tags/vX.Y.Z
```

Verify with `pplx-connector --check-versions`. Use a new version number for fixes. The highest numeric version wins. Suffixes like `-rc.1` keep test builds out of the list. Lightweight tags use the commit subject. A separate GitHub Release is optional.

## setup

Configure future launches. A running session keeps its current settings until stopped. Omitting model flags preserves earlier choices.

### First use

```sh
pplx-connector setup
```

If neither key is saved, the connector prompts for two values in order. Paste each value at the hidden prompt and press Enter. Characters are hidden as you type.

1. The Cloudflare **Tunnel token**. Paste only the token, omitting the installation command.
2. The **MCP API key**, a string of 64 characters from `0–9` and `a–f`. Use the same key in the Perplexity API Key field.

Enter Client ID and Client Secret in the Cloudflare Access section of Perplexity. See [where to get each value](cloudflare.en.md). Keep keys out of command-line arguments.

### Models and reasoning

| Flag | Effect |
| --- | --- |
| `--default-model MODEL` | Choose the primary model. Replace `MODEL` with an ID available to your account. Set it to `default` to let Codex CLI choose. |
| `--default-reasoning LEVEL` | Choose a default reasoning effort from the list below. |
| `--allow-model MODEL` | Allow an additional model for individual requests. Repeat the flag for each extra model in the same command. |

The accepted values for `LEVEL` are `default`, `none`, `minimal`, `low`, `medium`, `high`, `xhigh` and `max`. If unsure, start with `default` to let Codex CLI decide. The value `none` explicitly requests no reasoning effort. Individual models may support only some levels. Setup validates the ID format but cannot confirm access to a model.

**Example 1.** Change the primary model and reasoning. Substitute an ID from your account.

```sh
pplx-connector setup --no-store --default-model gpt-6.2-sol --default-reasoning medium
```

**Example 2.** Allow two additional models. Replace `MODEL_A` and `MODEL_B` with your model IDs.

```sh
pplx-connector setup --no-store --allow-model MODEL_A --allow-model MODEL_B
```

**Important.** Including `--allow-model` replaces the entire extra list. Supplying only `MODEL_B` drops a previously listed `MODEL_A`. The primary model is always available. Omitting the flag keeps the list unchanged.

For one request, ask Perplexity to “Call `ask_codex` with `model=MODEL_B` and `reasoning=high`.” These fields apply to that call only. Omitting them or passing `default` uses the active session settings.

**Example 3.** Restore Codex CLI defaults and restart. This keeps the extra model list.

```sh
pplx-connector stop
pplx-connector setup --no-store --default-model default --default-reasoning default
pplx-connector start
```

### Credentials and session-only use

Pick at most one flag from this table. You can combine any one of them with model settings.

| Flag | Effect |
| --- | --- |
| `--replace-tunnel-token` | Prompt for the tunnel token again. A missing or malformed saved MCP key also triggers a prompt. |
| `--replace-keys` | Prompt for both keys again. If the MCP key changes, also update the Perplexity API Key field. |
| `--no-store` | Write model preferences to disk without reading or writing credentials. Existing keys remain in place. |

Regular `setup` uses macOS Keychain, Linux Secret Service or Windows DPAPI encryption. If a credential store is unavailable, for example in WSL, set preferences with `setup --no-store` and use `start --prompt` for each session.

Model preferences live in `settings.json` under `~/Library/Application Support/pplx-codex/` on macOS, `$XDG_STATE_HOME/pplx-codex/` or `~/.local/state/pplx-codex/` on Linux and WSL, and `%LOCALAPPDATA%\pplx-codex\` on Windows. This file does not contain credentials.

## start

- `pplx-connector start` loads saved credentials and runs the local bridge and QUIC tunnel in the background.
- `pplx-connector start --prompt` asks for both keys for one session. Your stored credentials stay unchanged. The next ordinary `start` uses the credential store again.

Once the connector reports readiness you may close the terminal. Keep the computer awake and online. Under WSL, keep the distribution running. A second `start` during an active session returns an error.

A session lasts up to 45 minutes and accepts up to 10 calls, one at a time. Each call has up to 45 seconds within the remaining session time. An accepted call counts even if it times out. Once you reach the limit, use `stop` followed by `start`.

## status

Shows local readiness and, when available, the active model and reasoning level. Use the [test file](../examples/course-test.txt) in Perplexity to check the full route.

| Terminal message | What to do |
| --- | --- |
| Connector is off | Off. Run `start` or `start --prompt`. |
| Starting | Starting. Wait a few seconds and repeat `status`. |
| Running | The bridge and tunnel are ready. Try a Perplexity request. |
| Connection degraded | Part of the connection is unavailable. Check the network and [Cloudflare setup](cloudflare.en.md). |
| Stopping | Stopping. Wait for shutdown before restarting. |

## stop

Stops only the processes managed by the connector. Repeating `stop` is safe. Settings, keys and Cloudflare resources stay in place. To restart, use `pplx-connector stop` followed by `pplx-connector start` or `pplx-connector start --prompt`.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Command not found | Repeat [install](#install) from the project directory and open a new terminal. |
| Port in use | Run `status`. A manually started bridge or tunnel may be using `8790` or `20247`. |
| Credential store unavailable | Use `start --prompt` to enter both keys for one session. |
| `invalid_model` | Check `--allow-model` and restart the session. |
| `busy` or `session_closed` | Wait for the previous call to finish or start a new session, respectively. |
| MXC unavailable on Windows | Use [WSL 2](windows.en.md) with all components installed inside Linux. |

To test isolation from the project directory, use the separate bridge script. Its diagnostic flags are not accepted by `pplx-connector start`.

**macOS, Linux, WSL 2**

```sh
bridge/.venv/bin/python bridge/pplx_codex_text_bridge.py --codex-home bridge/codex-home --check-sandbox
```

**Windows PowerShell**

```powershell
.\bridge\.venv\Scripts\python.exe bridge\pplx_codex_text_bridge.py --codex-home bridge\codex-home --check-sandbox
```

`--codex-home` specifies the Codex profile directory. `--check-sandbox` tests filesystem isolation without starting the server. Replace it with `--diagnose` to also send a fixed test request to Codex. This may consume quota. The two modes are mutually exclusive.

For scripting, `status` can return exit code `0` even when the session is off. Code `1` indicates an execution failure and `2` indicates invalid arguments.
