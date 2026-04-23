"""HTTP bridge server for WinDbg (Python 3).

Exposes WinDbg operations via PyKD as a REST API that the CrewDBG
backend can call into. Runs inside the WinDbg process.

Security: Binds to 127.0.0.1 only. Optionally validates a shared secret token.
"""

from __future__ import annotations

import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from crewdbg_lib.bridge_handlers import ROUTE_TABLE
from crewdbg_lib.windbg_wrapper import WinDbgWrapper


class BridgeRequestHandler(BaseHTTPRequestHandler):
    """Handles incoming HTTP requests and dispatches to WinDbg handlers."""

    def log_message(self, format: str, *args) -> None:
        """Log to WinDbg output window instead of stderr."""
        if hasattr(self.server, "dbg") and self.server.dbg:
            self.server.dbg.log(f"[CrewDBG Bridge] {format % args}")

    def _read_json_body(self) -> dict:
        """Read and parse JSON request body."""
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        return json.loads(body.decode("utf-8"))

    def _send_json_response(self, data: dict, status: int = 200) -> None:
        """Send a JSON response."""
        response = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def _check_auth(self) -> bool:
        """Validate shared secret token if configured."""
        token = getattr(self.server, "auth_token", None)
        if token:
            provided = self.headers.get("X-Bridge-Token", "")
            if provided != token:
                self._send_json_response({"error": "Unauthorized"}, 401)
                return False
        return True

    def do_GET(self) -> None:
        """Handle GET requests (status/health check)."""
        if not self._check_auth():
            return

        path = self.path.strip("/")
        if path == "status":
            handler = ROUTE_TABLE.get("status")
            if handler:
                try:
                    with self.server.lock:
                        result = handler(self.server.dbg, {})
                    self._send_json_response(result)
                except Exception as e:
                    self._send_json_response({"error": str(e)}, 500)
            else:
                self._send_json_response({"error": "Status handler not found"}, 500)
        else:
            self._send_json_response({"error": "Use POST for API calls"}, 405)

    def do_POST(self) -> None:
        """Handle POST requests - dispatch to appropriate handler."""
        if not self._check_auth():
            return

        path = self.path.strip("/")
        handler = ROUTE_TABLE.get(path)

        if handler is None:
            self._send_json_response({"error": f"Unknown endpoint: {path}"}, 404)
            return

        try:
            params = self._read_json_body()
        except (ValueError, TypeError) as e:
            self._send_json_response({"error": f"Invalid JSON: {e}"}, 400)
            return

        try:
            with self.server.lock:
                result = handler(self.server.dbg, params)
            self._send_json_response(result)
        except Exception as e:
            self._send_json_response({"error": f"Handler error: {e}"}, 500)


class BridgeServer(HTTPServer):
    """HTTP server that holds a reference to the WinDbg wrapper."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9100, auth_token: str | None = None):
        self.dbg = WinDbgWrapper()
        self.auth_token = auth_token
        self.lock = threading.Lock()
        super().__init__((host, port), BridgeRequestHandler)

    def start_background(self) -> threading.Thread:
        """Start the server in a background thread."""
        thread = threading.Thread(target=self.serve_forever, daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        """Shut down the server."""
        self.shutdown()


# Global reference so we can stop it from the command script
_bridge_instance: BridgeServer | None = None


def start_bridge(port: int = 9100, auth_token: str | None = None) -> None:
    """Start the bridge server."""
    global _bridge_instance
    if _bridge_instance is not None:
        import pykd
        pykd.dprintln("[CrewDBG] Bridge already running. Stop it first.")
        return

    _bridge_instance = BridgeServer(port=port, auth_token=auth_token)
    _bridge_instance.start_background()

    import pykd
    pykd.dprintln(f"[CrewDBG] Bridge server started on 127.0.0.1:{port}")


def stop_bridge() -> None:
    """Stop the bridge server."""
    global _bridge_instance
    if _bridge_instance is None:
        import pykd
        pykd.dprintln("[CrewDBG] No bridge server running.")
        return

    _bridge_instance.stop()
    _bridge_instance = None

    import pykd
    pykd.dprintln("[CrewDBG] Bridge server stopped.")
