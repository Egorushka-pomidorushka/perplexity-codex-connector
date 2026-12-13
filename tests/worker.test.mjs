import test from "node:test";
import assert from "node:assert/strict";
import worker from "../worker/worker.js";

test("only /mcp reaches the service binding", async () => {
  for (const path of ["/", "/mcp/", "/other"]) {
    const response = await worker.fetch(new Request("https://example.test" + path), {});
    assert.equal(response.status, 404);
  }
});

test("forward MCP to a fixed target and keep Access secrets at the edge", async () => {
  const request = new Request("https://example.test/mcp?omit=1", {
    method: "POST",
    headers: {
      "CF-Access-Client-Secret": "fixture",
      "CF-Access-Client-Id": "fixture",
      cookie: "fixture",
      authorization: "Bearer fixture",
      "mcp-session-id": "test",
      "content-type": "application/json",
    },
    body: "{}",
  });
  // Node's Fetch implementation needs duplex for streaming request bodies.
  // Cloudflare Workers accepts the stream directly.
  const NativeRequest = globalThis.Request;
  class WorkerRequest extends NativeRequest {
    constructor(url, options) {
      super(url, { ...options, duplex: "half" });
    }
  }
  const upstream = new Response("accepted", { status: 202 });
  let forwarded;
  const env = { MCP_MAC: { fetch(r) { forwarded = r; return upstream; } } };
  try {
    globalThis.Request = WorkerRequest;
    assert.equal(await worker.fetch(request, env), upstream);
  } finally {
    globalThis.Request = NativeRequest;
  }
  assert.equal(forwarded.url, "http://127.0.0.1:8790/mcp");
  assert.equal(forwarded.method, "POST");
  assert.equal(forwarded.redirect, "manual");
  assert.deepEqual(Object.fromEntries(forwarded.headers), {
    authorization: "Bearer fixture",
    "content-type": "application/json",
    "mcp-session-id": "test",
  });
  assert.equal(await forwarded.text(), "{}");
});
