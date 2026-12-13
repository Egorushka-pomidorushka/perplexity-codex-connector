# Changelog

## Unreleased

- Added Linux, WSL 2 and native Windows 11 support with a required MXC compatibility check.
- Added Linux Secret Service, Windows DPAPI and optional per-session credential prompts.
- Added bilingual platform guides and a step-by-step Cloudflare walkthrough.
- Extended CI to test background sessions on three operating systems. Windows runners without MXC verify refusal to start. Successful MXC isolation remains unverified.

## v0.1.0 · 2026-12-13

First public release for macOS.

- Call `ask_codex` from Perplexity with a question and selected excerpts.
- Choose default and per-request model and reasoning settings.
- Manage the MCP bridge and QUIC tunnel with `pplx-connector` from any directory.
- Deploy the included Cloudflare Worker using your own VPC Service and Access policy.
- Run the CLI, MCP and Worker tests locally or in GitHub Actions.

See the [English setup guide](docs/macos.en.md) or [инструкцию на русском](docs/macos.md). Each installation needs its own credentials. Windows and Linux are untested.
