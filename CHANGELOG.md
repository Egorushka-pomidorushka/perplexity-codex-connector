# Changelog

## v0.3.1 · 2026-12-15

- The CLI and bridge diagnostics now use English by default and Russian on Russian-language systems. Use `language en`, `language ru` or `language auto` to save a preference, or `--lang` for one command.
- Release summaries can include English and Russian in the same annotated tag.
- Check the installed version offline with `--version` and browse stable releases with `--check-updates` or `--check-versions`.
- Use `update` for the latest stable release or `update X.Y.Z` to switch versions. See the [one-time upgrade instructions](docs/cli.en.md#update) for older installations.

## v0.2.0 · 2026-12-13

- Added Linux support and a native Windows 11 launcher. Native Windows requires Microsoft Execution Containers (MXC). Use the [WSL 2 setup](docs/windows.en.md) on systems without MXC.
- Added Linux Secret Service, Windows DPAPI and optional per-session credential prompts.
- Added bilingual platform guides and a step-by-step Cloudflare walkthrough.
- Documented every command and flag in [English](docs/cli.en.md) and [Russian](docs/cli.md). Added help text and examples to the CLI.
- Tested background sessions on macOS, Ubuntu and Windows with Python 3.11 and 3.15. Windows CI verified DPAPI and refusal to start without MXC. A successful native MXC launch and end-to-end Perplexity calls on Windows, WSL 2 and Linux remain unverified.

## v0.1.0 · 2026-12-13

First public release for macOS.

- Call `ask_codex` from Perplexity with a question and selected excerpts.
- Choose default and per-request model and reasoning settings.
- Manage the MCP bridge and QUIC tunnel with `pplx-connector` from any directory.
- Deploy the included Cloudflare Worker using your own VPC Service and Access policy.
- Run the CLI, MCP and Worker tests locally or in GitHub Actions.

See the [English setup guide](docs/macos.en.md) or [инструкцию на русском](docs/macos.md). Each installation needs its own credentials. Windows and Linux are untested.
