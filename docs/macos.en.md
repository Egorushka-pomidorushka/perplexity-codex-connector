# Set up on macOS

**English** · [Русский](macos.md) · [README](../README.md)

Use your own Cloudflare account, Worker, VPC Service, tunnel and Access service token. A `workers.dev` hostname is sufficient. The local pilot used Codex CLI 0.177.3, cloudflared 2026.12.0 and Python 3.15.2. You also need Git, Node.js with npm and access to remote MCP connectors in Perplexity.

## 1. Prepare a dedicated profile

Install [Codex CLI](https://learn.chatgpt.com/docs/cli) and [cloudflared](https://developers.cloudflare.com/tunnel/get-started/). From the repository root, create a Python environment, log in with a separate Codex profile and run the isolation check.

```sh
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py \
  --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

Run this in a regular macOS Terminal window. A nested sandbox may prevent macOS from applying the profile. If the check fails, verify [Codex permissions](https://learn.chatgpt.com/docs/permissions) before continuing. The bridge repeats this check before listening on port 8790.

For existing pilot installations the launcher also looks for `.venv` and `codex-home` under `~/pplx-codex-bridge`. It prefers each item in `bridge/` when present.

## 2. Configure Cloudflare

1. Create a remotely managed [Cloudflare Tunnel](https://developers.cloudflare.com/workers-vpc/configuration/tunnel/). Keep its token in your password manager for the local setup. Workers VPC requires QUIC and outbound UDP on port 7844.
2. Create an [HTTP VPC Service](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/) targeting `127.0.0.1:8790` through that tunnel. No public tunnel hostname is needed.
3. Copy the Worker template and replace the zero UUID in `worker/wrangler.toml` with your VPC Service ID. Choose an unused Worker name in your account to avoid replacing an existing deployment.

   ```sh
   cp worker/wrangler.toml.example worker/wrangler.toml
   ```

4. Sign in to the right Cloudflare account and deploy from the Worker directory. Save the resulting HTTPS URL and append `/mcp`.

   ```sh
   (cd worker && npx wrangler login && npx wrangler deploy)
   ```

5. Before starting the connector, enable [Cloudflare Access for the Worker](https://developers.cloudflare.com/workers/configuration/cloudflare-access/). Create a [service token](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) for Perplexity and configure a **Service Auth** policy allowing only that token. Keep its Client ID and Client Secret for Perplexity. Verify that unauthenticated access to your Worker URL with `/mcp` is denied. A typical Service Auth denial returns HTTP 403.
6. Generate a separate MCP API key, 64 lowercase hexadecimal characters. The following command places the key on your clipboard. Store it securely, use it for local setup and Perplexity, then clear the clipboard.

   ```sh
   openssl rand -hex 32 | tr -d '\n' | pbcopy
   ```

## 3. Install and start

Return to the repository root. Run `./pplx_connector.py install` once. If prompted, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` and open a new Terminal window.

```sh
pplx-connector setup
pplx-connector start
pplx-connector status
```

At the hidden prompts, enter the **tunnel token** first and the **MCP API key** second. The launcher verifies both values in macOS Keychain. Use [model settings](../README.md#choose-a-model) to override CLI defaults.

Stop any manually started bridge on port 8790 before starting the managed session. The tunnel readiness endpoint uses port 20247. Both listeners should stay on loopback. A local request without the MCP key should return 401.

```sh
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8790/mcp
```

## 4. Connect Perplexity

In [remote connector settings](https://www.perplexity.ai/help-center/en/articles/13915507-adding-custom-remote-connectors), add a custom remote MCP connector.

| Field | Value |
| --- | --- |
| Server | Your HTTPS Worker URL ending in `/mcp` |
| Transport | Streamable HTTP |
| Authentication | API Key with the MCP key from step 2 |
| Network access | Cloudflare Access with the service token Client ID and Client Secret |

Try the [synthetic example](../README.md#try-it-in-a-project). End the session with `pplx-connector stop`. When rotating the tunnel token use `pplx-connector setup --replace-tunnel-token`. To replace both local keys, use `pplx-connector setup --replace-keys` and update the Perplexity API key too. Restart the session to apply changes.
