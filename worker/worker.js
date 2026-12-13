export default {
  async fetch(request, env) {
    if (new URL(request.url).pathname !== "/mcp") {
      return new Response("Not found", { status: 404 });
    }
    const headers = new Headers();
    for (const name of ["authorization", "accept", "content-type",
      "mcp-protocol-version", "mcp-session-id", "mcp-method", "last-event-id"]) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    return env.MCP_MAC.fetch(new Request("http://127.0.0.1:8790/mcp", {
      method: request.method, headers, body: request.body, redirect: "manual",
    }));
  },
};
