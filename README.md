# Perplexity Codex Connector

**English** · [Русский](README.ru.md) &nbsp; [![CI](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml) &nbsp; [MIT](LICENSE)

Ask Codex for a second opinion from a Perplexity project chat. Perplexity calls the `ask_codex` tool with a question and selected excerpts. The bridge runs Codex CLI on your computer and returns a text answer to the same chat.

For example, ask Perplexity to check an explanation against a paragraph from your notes. Perplexity selects the paragraph and can flag differences between the two answers. Your computer needs to be awake and online during the session.

```text
Perplexity → Cloudflare Access → Worker /mcp → VPC Service
                                                   ↓
Codex CLI  ← Python MCP bridge on 127.0.0.1:8790 ← cloudflared
```

**[Command and flag reference](docs/cli.en.md)** · In your terminal, run `pplx-connector --help` or `pplx-connector setup --help`.

## Get started

You need Python 3.11+, Node.js with npm, Codex CLI, `cloudflared`, a Cloudflare account and remote MCP access in Perplexity.

**1. Choose your computer.** Follow one guide to install the command and verify the Codex sandbox.

| System | Installation | Credentials |
| --- | --- | --- |
| macOS | [Terminal](docs/macos.en.md) | Keychain |
| Linux | [Ubuntu, Debian and other distributions](docs/linux.en.md) | Secret Service or session prompts |
| Windows 11 with MXC | [Native PowerShell](docs/windows.en.md) | Windows DPAPI |
| Windows without MXC | [Set up WSL 2](docs/windows.en.md) → [Ubuntu](docs/linux.en.md) | Session prompts or Linux keyring |

Native Windows requires Microsoft Execution Containers (MXC). The hosted Windows runner lacks MXC, so a successful native sandbox launch still needs verification on a compatible PC. If your check fails, keep isolation enabled and use the Linux guide inside WSL 2.

**2. [Connect Cloudflare and Perplexity](docs/cloudflare.en.md).** Follow the dashboard shortcuts, copy each value into its matching field and check access before starting. Keep the checkout in place.

**3. Start a session.** Once configured, run these from any directory.

```sh
pplx-connector start
pplx-connector status
# When you finish
pplx-connector stop
```

Use `pplx-connector start --prompt` to enter both keys for one session without saving them. Use `setup --no-store` for model settings without accessing a credential store.

`start` waits for the tunnel and bridge, then runs them in the background. `status` reports local readiness. To check the entire route, use the example below.

## Language

The interface defaults to English and automatically uses Russian on Russian-language systems. Run `pplx-connector language` to see the current setting. Save a choice with `pplx-connector language en` or `pplx-connector language ru`. Restore automatic selection with `pplx-connector language auto`. To switch just once, try `pplx-connector --lang en --help`.

## Updates

Run `pplx-connector --version` offline or use `pplx-connector --check-updates` (also `--check-versions`) to list stable releases with short descriptions. You can check during a session.

```sh
pplx-connector stop
pplx-connector update
pplx-connector start
```

Pass a release number after `update` to select a specific version. For v0.1.0 and v0.2.0, [upgrade once with Git](docs/cli.en.md#update). The guide also covers rollbacks and publishing releases.

## Try it in a project

1. Attach [course-test.txt](examples/course-test.txt) to a test project in Perplexity.
2. Ask “Use `ask_codex` to read the COURSE_TEST line I provided and return its last eight characters.”
3. Look for an actual tool call in the chat and check for `39bf275d`. Perplexity may ask you to confirm.

To let Perplexity decide when to call the tool, add this to your project instructions.

> When a second opinion would help, call Codex MCP. Send a focused question and only the relevant excerpts to `ask_codex`. Pass any requested model and reasoning level in the corresponding fields. Use the answer and explain any important disagreements.

## Choose a model

Use model IDs available to your Codex account. For example, set a default and allow one alternative.

```sh
pplx-connector setup --default-model gpt-6.2-sol --default-reasoning medium --allow-model gpt-6.1-terra
```

Changes apply on the next `start`. If a session is active, stop it first. To switch for one request, ask Perplexity to pass `model=gpt-6.1-terra` and `reasoning=high` to `ask_codex`. Each setup command that includes `--allow-model` replaces the extra list. Repeat that flag in the same command to allow several models.

## Limits and privacy

| Scope | Limit |
| --- | --- |
| Session | 45 minutes, up to 10 accepted calls, one at a time |
| Call | 45 seconds or the remaining session time, whichever is shorter |
| UTF-8 text | 2 KiB question, 8 KiB excerpts, 4 KiB answer |

An accepted call counts even if it times out. After the tenth call, stop and start a new session to continue. The bridge marks shortened answers with `truncated`.

The CLI runs on your computer. Text passes through Perplexity and Cloudflare and is sent to OpenAI for inference. Use only material you can share with these services. See [security and credential handling](SECURITY.md).

## Development

From the repository root with the virtual environment installed and Node.js 24 available, run the commands below. On Windows, replace `bridge/.venv/bin/python` with `.\bridge\.venv\Scripts\python.exe`.

```sh
bridge/.venv/bin/python -m unittest discover -s tests -v
node --test tests/worker.test.mjs
```

The tests use synthetic data, an in-process MCP client and stand-ins for external services. [CI](.github/workflows/ci.yml) also runs the Codex filesystem isolation check using an empty profile. It reports a skip when Windows lacks MXC and the bridge rejects startup.

[Release notes](CHANGELOG.md) · [MIT license](LICENSE) · Independent community project
