"""Private subprocess fixture using two short-lived, loopback-only HTTP servers."""
import os
import sys
import time
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer
from pathlib import Path


def serve(port, code):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(code)
            self.end_headers()

    with TCPServer(("127.0.0.1", port), Handler) as server:
        server.timeout = 0.2
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            server.handle_request()


if __name__ == "__main__":
    if sys.argv[1] == "_supervise":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import pplx_connector as cli
        cli.STATE = Path(os.environ["TEST_STATE_DIR"])
        cli.MCP_PORT = int(os.environ["TEST_MCP_PORT"])
        cli.METRICS_PORT = int(os.environ["TEST_TUNNEL_PORT"])
        cli.START_TIMEOUT = 10
        cli.commands = lambda settings: {
            "MCP": [sys.executable, __file__, str(cli.MCP_PORT), "401"],
            "cloudflared": [sys.executable, __file__, str(cli.METRICS_PORT), "200"],
        }
        sys.exit(cli.main())
    serve(int(sys.argv[1]), int(sys.argv[2]))
