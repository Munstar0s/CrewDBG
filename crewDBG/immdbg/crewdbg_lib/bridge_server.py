"""HTTP bridge server that exposes ImmLib as a REST API (Python 2.7 compatible).

This server runs inside the Immunity Debugger process and accepts JSON
requests from the crewAI backend, translating them into ImmLib API calls.

Security: Binds to 127.0.0.1 only. Optionally validates a shared secret token.
"""

import json
import threading
import BaseHTTPServer

from bridge_handlers import ROUTE_TABLE


class BridgeRequestHandler(BaseHTTPServer.BaseHTTPRequestHandler):
    """Handles incoming HTTP requests and dispatches to ImmLib handlers."""

    def log_message(self, format, *args):
        """Log to Immunity Debugger log window instead of stderr."""
        if hasattr(self.server, "imm") and self.server.imm:
            self.server.imm.log("[crewAI Bridge] %s" % (format % args))

    def _read_json_body(self):
        """Read and parse JSON request body."""
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        return json.loads(body)

    def _send_json_response(self, data, status=200):
        """Send a JSON response."""
        response = json.dumps(data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(response))
        self.end_headers()
        self.wfile.write(response)

    def _check_auth(self):
        """Validate shared secret token if configured."""
        token = getattr(self.server, "auth_token", None)
        if token:
            provided = self.headers.get("X-Bridge-Token", "")
            if provided != token:
                self._send_json_response({"error": "Unauthorized"}, 401)
                return False
        return True

    def do_GET(self):
        """Handle GET requests (status/health check)."""
        if not self._check_auth():
            return

        path = self.path.strip("/")
        if path == "status":
            handler = ROUTE_TABLE.get("status")
            if handler:
                try:
                    with self.server.lock:
                        result = handler(self.server.imm, {})
                    self._send_json_response(result)
                except Exception as e:
                    self._send_json_response({"error": str(e)}, 500)
            else:
                self._send_json_response({"error": "Status handler not found"}, 500)
        else:
            self._send_json_response({"error": "Use POST for API calls"}, 405)

    def do_POST(self):
        """Handle POST requests - dispatch to appropriate handler."""
        if not self._check_auth():
            return

        path = self.path.strip("/")
        handler = ROUTE_TABLE.get(path)

        if handler is None:
            self._send_json_response(
                {"error": "Unknown endpoint: %s" % path}, 404
            )
            return

        try:
            params = self._read_json_body()
        except (ValueError, TypeError) as e:
            self._send_json_response(
                {"error": "Invalid JSON: %s" % str(e)}, 400
            )
            return

        try:
            with self.server.lock:
                result = handler(self.server.imm, params)
            self._send_json_response(result)
        except Exception as e:
            self._send_json_response(
                {"error": "Handler error: %s" % str(e)}, 500
            )


class BridgeServer(BaseHTTPServer.HTTPServer):
    """HTTP server that holds a reference to the ImmLib debugger instance."""

    def __init__(self, imm, host="127.0.0.1", port=9100, auth_token=None):
        self.imm = imm
        self.auth_token = auth_token
        self.lock = threading.Lock()
        BaseHTTPServer.HTTPServer.__init__(
            self, (host, port), BridgeRequestHandler
        )

    def start_background(self):
        """Start the server in a background thread."""
        thread = threading.Thread(target=self.serve_forever)
        thread.daemon = True
        thread.start()
        return thread

    def stop(self):
        """Shut down the server."""
        self.shutdown()


# Global reference so we can stop it from the PyCommand
_bridge_instance = None


def start_bridge(imm, port=9100, auth_token=None):
    """Start the bridge server. Called from the PyCommand."""
    global _bridge_instance
    if _bridge_instance is not None:
        imm.log("[CrewDBG] Bridge already running. Stop it first.")
        return

    _bridge_instance = BridgeServer(imm, port=port, auth_token=auth_token)
    _bridge_instance.start_background()
    imm.log("[CrewDBG] Bridge server started on 127.0.0.1:%d" % port)


def stop_bridge(imm):
    """Stop the bridge server. Called from the PyCommand."""
    global _bridge_instance
    if _bridge_instance is None:
        imm.log("[CrewDBG] No bridge server running.")
        return

    _bridge_instance.stop()
    _bridge_instance = None
    imm.log("[CrewDBG] Bridge server stopped.")
