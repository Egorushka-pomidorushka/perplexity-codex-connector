# Perplexity Codex Connector

**English** · [Русский](README.ru.md) &nbsp; [![CI](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Egorushka-pomidorushka/perplexity-codex-connector/actions/workflows/ci.yml) &nbsp; [MIT](LICENSE)

Ask Codex for a second opinion from a Perplexity project chat. Perplexity calls the `ask_codex` tool with a question and selected excerpts. The bridge runs Codex CLI on your Mac and returns a text answer to the same chat.

For example, ask Perplexity to check an explanation against a paragraph from your notes. Perplexity selects the paragraph and can flag differences between the two answers. Your Mac needs to be awake and online during the session.

```text
Perplexity → Cloudflare Access → Worker /mcp → VPC Service
                                                   ↓
Codex CLI  ← Python MCP bridge on 127.0.0.1:8790 ← cloudflared
```

**Platform** · macOS only. The CLI currently prints status and error messages in Russian. [Windows and Linux notes](docs/windows-linux.md)

## Get started

You need Python 3.11+, Node.js and npm, Codex CLI, `cloudflared`, a Cloudflare account and remote MCP access in Perplexity.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
```

Follow the [macOS setup guide](docs/macos.en.md) to create a dedicated Codex profile, check isolation, deploy your Worker, protect it with Access, and install the command. Keep the checkout in place. The command links to `pplx_connector.py`.

Once configured, run these from any directory.

```sh
pplx-connector start
pplx-connector status
# When you finish
pplx-connector stop
```

`start` waits for the tunnel and bridge, then runs them in the background. `status` reports local readiness. To check the entire route, use the example below.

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

The CLI runs on your Mac. Text passes through Perplexity and Cloudflare and is sent to OpenAI for inference. Use only material you can share with these services. See [security and credential handling](SECURITY.md).

## Development

From the repository root with the [virtual environment](docs/macos.en.md) installed and Node.js 24 available, run

```sh
bridge/.venv/bin/python -m unittest discover -s tests -v
node --test tests/worker.test.mjs
```

The tests use synthetic data, an in-process MCP client and stand-ins for external services. [CI](.github/workflows/ci.yml) also runs the Codex filesystem isolation check on macOS with an empty profile.

[Release notes](CHANGELOG.md) · [MIT license](LICENSE) · Independent community project
