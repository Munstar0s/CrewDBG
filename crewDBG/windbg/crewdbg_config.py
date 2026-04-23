"""Configuration for CrewDBG WinDbg PyCommands."""

# CrewDBG backend server URL
CREWDBG_SERVER_URL = "http://127.0.0.1:8000"

# Bridge server settings
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 9100

# Optional auth token (set to None to disable)
BRIDGE_AUTH_TOKEN = None

# Timeout for requests to the CrewDBG server (seconds)
REQUEST_TIMEOUT = 300
