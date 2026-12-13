# Security and privacy

This connector is intended for one trusted operator on macOS. Run it from a trusted checkout on a machine you control. Anyone who can modify the installed script or its dependencies can affect the next run. The server does not separate multiple users.

## Data flow

Perplexity chooses the question and excerpts. Cloudflare forwards the request to your Mac. Codex CLI sends text to OpenAI for inference and returns the answer to Perplexity. Choose non-sensitive material and check the policies of each service. Avoid request-body logging, debug traces and screenshots of credentials.

The Worker forwards a small list of HTTP headers and only routes `/mcp` to a fixed VPC service. **Cloudflare Access is configured separately.** Protect the production hostname, leave previews disabled and verify unauthenticated requests are denied before connecting the tunnel. Keep the local bridge and metrics endpoints on loopback.

## Secrets

| Credential | Where it belongs |
| --- | --- |
| Tunnel token | macOS Keychain, passed to cloudflared |
| MCP API key | Perplexity and macOS Keychain, passed to the bridge |
| Access Client ID and Client Secret | Cloudflare Access and Perplexity network settings |
| Codex login | Dedicated local Codex profile |

Do not publish `bridge/codex-home`, `worker/wrangler.toml`, environment files, private logs, or local settings. Treat clipboard history and backups as sensitive. If a credential is exposed, stop the connector, revoke or replace it at the issuing service, update both ends as applicable and retest with synthetic data.

## Isolation and limits

The bridge checks that sandboxed commands can read a workspace test file, cannot read a sibling test file and cannot write to the workspace. It refuses to open its listener if that check fails. The check covers these filesystem operations only. The CLI itself needs a network connection for inference.

Each call uses a temporary workspace. The bridge restricts model choices, disables tools including shell and web search, sets a network restriction for sandboxed commands and limits input, output, concurrency and session duration. Treat excerpts and model output as untrusted text. Review responses before acting on them.

## Reporting concerns

If GitHub offers **Report a vulnerability** on the repository's Security tab, use that private channel. Otherwise open an issue asking for a private contact method and omit sensitive details. Include the affected version, platform and a description using synthetic data when reporting privately.
