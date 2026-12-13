# Set up Cloudflare and Perplexity

**English** · [Русский](cloudflare.md) · [README](../README.md)

Prepare your computer first using the [Windows](windows.en.md), [Linux or WSL 2](linux.en.md) or [macOS](macos.en.md) guide. Open a terminal in the folder containing `pplx_connector.py`. If a session is already running, use `pplx-connector stop` before changing your deployment.

Use one Cloudflare account throughout. You can use the provided `workers.dev` hostname without purchasing a domain. When a shortcut prompts for an account, pick the same one each time.

**Dashboard shortcuts** · [Tunnel](https://dash.cloudflare.com/?to=/:account/workers/vpc/tunnels) → [VPC Service](https://dash.cloudflare.com/?to=/:account/workers/vpc) → [Worker](https://dash.cloudflare.com/?to=/:account/workers-and-pages) → [Service Tokens](https://one.dash.cloudflare.com/?to=/:account/access/service-auth/service-tokens) → Worker protection → Perplexity.

## Keep these values separate

Use a password manager. Keep secrets out of chats, screenshots and Git.

| Value | Destination |
| --- | --- |
| Tunnel token | First hidden prompt in `pplx-connector setup` |
| VPC Service ID | `service_id` in `worker/wrangler.toml` |
| Worker URL ending in `/mcp` | Perplexity server URL |
| Client ID and Client Secret | Cloudflare Access fields in Perplexity |
| MCP API key you generate locally | Second setup prompt and the Perplexity API Key field |

## 1. Create a tunnel to your computer

1. Sign in to [Cloudflare](https://dash.cloudflare.com/). Open [Workers VPC → Tunnels](https://dash.cloudflare.com/?to=/:account/workers/vpc/tunnels) or [Networking → Tunnels](https://dash.cloudflare.com/?to=/:account/tunnels).
2. Choose **Create** or **Create tunnel**. If prompted for a type, choose **Cloudflared** and dashboard management. Name it `pplx-computer` and select **Save tunnel**.
3. Pick your OS. Leave the service installation command unused. You have already installed the executable and the connector will start it for you.
4. Open **Networking → Tunnels → pplx-computer → Overview**. Copy **Tunnel token**. If only a command is shown, take the long value after `--token` or `service install`. Omit quotes, spaces and the rest of the command.

**Checkpoint.** The tunnel appears in the list. An **Inactive** or **Down** status is expected before launch. Skip public hostnames and website routes.

## 2. Point a VPC Service at the local bridge

Open [Workers VPC](https://dash.cloudflare.com/?to=/:account/workers/vpc) → **VPC Services → Create**.

| Field | Value |
| --- | --- |
| Service name | `pplx-local` |
| Type | `HTTP` |
| Tunnel | `pplx-computer` from step 1 |
| Host or IP address | `127.0.0.1` alone, without a scheme, port or path |
| Ports | **Provide port values**, HTTP port `8790`. HTTPS is unnecessary |
| DNS Resolver | **Use tunnel as resolver** |

Select **Create service**. Open `pplx-local` and copy **Service ID**. Check the label carefully because a Tunnel ID has a similar format. If the create button is missing, check your account and the **Connectivity Directory Admin** role.

## 3. Deploy the Worker

The Worker accepts requests on `workers.dev` and forwards them to your VPC Service. In the repository root, run the commands for your system. Skip the copy step if you already have `worker/wrangler.toml`.

**Windows PowerShell**

```powershell
Copy-Item worker/wrangler.toml.example worker/wrangler.toml
notepad worker/wrangler.toml
```

**macOS, Linux, WSL**

```sh
cp worker/wrangler.toml.example worker/wrangler.toml
nano worker/wrangler.toml
```

Replace the zero UUID after `service_id =` with the **Service ID** from step 2. Keep the quotes. Pick an unused Worker `name` such as `pplx-codex-demo`. Keep `binding = "MCP_MAC"` on every OS because the Worker code refers to that exact name. Save the file. In nano, press Ctrl+O, Enter and Ctrl+X.

Run these commands one at a time. If PowerShell blocks scripts, use `npx.cmd` in place of `npx`.

```sh
cd worker
npx wrangler login
npx wrangler whoami
npx wrangler deploy
cd ..
```

Approve sign-in in your browser. Check the account printed by `whoami` before deploying. If Wrangler warns that an unrelated Worker will be replaced, stop and choose another name. On first deployment you may be asked to register a free `workers.dev` subdomain.

**Checkpoint.** Find the HTTPS address in the deployment output or open your Worker in [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages). For a Worker at `https://pplx-codex-demo.example.workers.dev`, use `https://pplx-codex-demo.example.workers.dev/mcp` in Perplexity. Substitute your actual hostname. Leave the connector stopped for now.

## 4. Issue a service token for Perplexity

1. Choose **Zero Trust** in the [Cloudflare dashboard](https://dash.cloudflare.com/). On first use, pick a team name and complete [onboarding](https://developers.cloudflare.com/cloudflare-one/setup/). Review any plan selection before confirming.
2. Open **Access controls → Service credentials → [Service Tokens](https://one.dash.cloudflare.com/?to=/:account/access/service-auth/service-tokens)**.
3. Select **Create Service Token**, name it `perplexity-client`, choose an expiration period and select **Generate token**.
4. Save the **Client ID** and **Client Secret** separately. Copy only their values. You might be unable to view the secret again. Note the expiry date.

## 5. Restrict access to this service token

1. Go to **Zero Trust → Access controls → Policies → Add a policy**.
2. Name the policy `pplx-only` and choose **Action → Service Auth**. Under **Include** set **Selector → Service Token** and **Value → perplexity-client**. Select **Save**.
3. Return to [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages). Select your Worker from step 3 and open **Access → Protect this Worker behind Access**. The account-wide **Protect all Workers** option affects other projects.
4. Choose **All traffic** to protect production. Under **Authentication policy** choose the existing `pplx-only` policy. Check for additional allow or bypass rules and select **Apply Access**.
5. If there is no **Access** tab, verify Zero Trust onboarding. For dashboards with hostname-based protection, use **Settings → Domains & Routes → …** next to `workers.dev` and enable **Cloudflare Access**. Open the corresponding app in **Zero Trust → Access controls → Applications → Edit → Policies**. Replace the default allow rule with `pplx-only` and save. Use one protection method.

**Before starting the connector**, open your URL ending in `/mcp` in a private browser window. With only Service Auth configured, a request without credentials should be refused, usually with **403**. Check the HTTP status from your terminal with your own URL. Use `curl.exe` on Windows.

```sh
curl -i https://pplx-codex-demo.example.workers.dev/mcp
```

A sign-in page suggests an interactive policy. A bridge response, tunnel error or **5xx** does not establish that Access is protecting the endpoint. Check the hostname, traffic scope and policy before continuing.

## 6. Generate the MCP key and start a session

Run one command in a private terminal and store the 64 random hexadecimal characters as **MCP API key**. Keep the terminal off screen shares.

- Windows — `py -3 -c "import secrets; print(secrets.token_hex(32))"`
- macOS, Linux and WSL — `python3 -c "import secrets; print(secrets.token_hex(32))"`

In a fresh terminal where the installed command is available, run

```sh
pplx-connector setup
pplx-connector start
pplx-connector status
```

Paste the **Tunnel token** from step 1 at the first hidden prompt and the **MCP API key** at the second. For sessions without stored keys, replace `setup` and `start` with `pplx-connector start --prompt` each time.

**Checkpoint.** Look for “Работает” (running) and a connected tunnel. On the host, `curl -i http://127.0.0.1:8790/mcp` without the key should return **401**. Use `curl.exe` on Windows.

## 7. Connect Perplexity

On the web, open **Plugins → Add custom → Add MCP connector → Remote**. See [Perplexity's connector instructions](https://www.perplexity.ai/help-center/en/articles/13915507-adding-custom-remote-connectors) if your layout differs.

| Field | Value |
| --- | --- |
| Name | `Codex` |
| Server URL | Your HTTPS Worker address with exactly one `/mcp` suffix |
| Transport | **Streamable HTTP** |
| Authentication → API Key | The key from step 6 without a `Bearer` prefix |
| Network access → Cloudflare Access | **Client ID** and **Client Secret** from step 4 |

Save and enable the connector in a chat. Attach [course-test.txt](../examples/course-test.txt) and ask “Call ask_codex with the COURSE_TEST line and return the final eight characters of its value.” Check that an actual tool call appears and the answer is `39bf275d`. Run `pplx-connector stop` when finished.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Tunnel missing in VPC | Use the same Cloudflare account for steps 1 and 2 |
| QUIC unavailable | Confirm the tunnel token, outbound UDP 7844 and that a second cloudflared service is not running |
| Perplexity gets 403 | Check the service token expiry, both Access fields, Include selector and Worker policy |
| Perplexity gets 401 | Match the MCP keys. Use `setup --replace-keys` and update Perplexity too |
| 404 | Check the Worker hostname and exact `/mcp` path without a trailing slash |
| 5xx or disconnected | Check `status`, HTTP port 8790 and Service ID. Redeploy after editing TOML |
| Rotated tunnel token | Run `pplx-connector stop`, `pplx-connector setup --replace-tunnel-token` and `pplx-connector start` |

[Workers VPC](https://developers.cloudflare.com/workers-vpc/get-started/) · [Tunnel tokens](https://developers.cloudflare.com/tunnel/reference/tunnel-tokens/) · [Service tokens](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) · [Policies](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/policy-management/) · [Worker protection](https://developers.cloudflare.com/workers/configuration/cloudflare-access/)
