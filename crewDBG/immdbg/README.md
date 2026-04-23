# CrewDBG - Immunity Debugger Side

This directory contains the Python 2.7 components that run **inside** Immunity Debugger. They provide:

1. A **bridge server** that exposes ImmLib as a REST API
2. **PyCommands** for interacting with CrewDBG from the debugger command bar

## Installation

Copy this entire directory structure into Immunity Debugger's PyCommands folder:

```
C:\Program Files\Immunity Inc\Immunity Debugger\PyCommands\
├── crewdbg.py                  # Main PyCommand
├── crewdbg_bridge.py           # Bridge server PyCommand
├── crewdbg_config.py           # Configuration
└── crewdbg_lib/                # Bridge library
    ├── __init__.py
    ├── bridge_server.py
    ├── bridge_handlers.py
    └── utils.py
```

> **Note:** The exact PyCommands path depends on your Immunity Debugger installation. Check `Options → Directories → PyCommands` in the debugger.

No additional Python packages need to be installed on the ImmDbg side -- everything uses Python 2.7 standard library modules (`BaseHTTPServer`, `json`, `threading`, `urllib2`).

## Files

### `crewdbg_bridge.py` -- Bridge Server PyCommand

Starts/stops the HTTP bridge server that exposes ImmLib to the CrewDBG backend.

**Usage:**

```
!crewdbg_bridge start [port]    # Start bridge (default: port 9100)
!crewdbg_bridge stop            # Stop bridge
!crewdbg_bridge status          # Check if bridge is running
```

**What it does:**

When started, it launches a background HTTP server (on `127.0.0.1` only) that accepts JSON POST requests and translates them into ImmLib API calls. The CrewDBG tools on the Python 3 side call into this server to read memory, disassemble code, set breakpoints, etc.

**Security:**

- Binds to `127.0.0.1` only -- no remote access by default
- Optional token authentication via `X-Bridge-Token` header (configure in `crewdbg_config.py`)
- Thread-safe: all ImmLib calls are serialized with a lock

### `crewdbg.py` -- Main Analysis PyCommand

Sends analysis requests to the CrewDBG server and displays results.

**Usage:**

```
!crewdbg analyze <prompt>       # General analysis (single agent, all tools)
!crewdbg exploit <prompt>       # Exploit development workflow (4 agents)
!crewdbg malware <prompt>       # Malware analysis workflow (2 agents)
!crewdbg vuln <prompt>          # Vulnerability analysis workflow (2 agents)
!crewdbg status                 # Check server connectivity
```

**Examples:**

```
!crewdbg analyze What is the current function doing? Disassemble and explain.
!crewdbg exploit The program crashes with EIP=41414141. Find the overflow offset and build a ROP chain.
!crewdbg malware Set breakpoints on CreateFile, WriteFile, and connect. Trace the next 50 API calls.
!crewdbg vuln Analyze the crash state. Is this exploitable? What type of vulnerability is it?
```

**What it does:**

1. Captures current debugger context (registers, EIP, current module, current instruction)
2. Sends a JSON POST to `http://127.0.0.1:8000/analyze` with the prompt and context
3. Displays the analysis result in the Immunity Debugger log window

### `crewdbg_config.py` -- Configuration

Edit this file to change:

```python
# CrewDBG backend server URL
CREWAI_SERVER_URL = "http://127.0.0.1:8000"

# Bridge server settings
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 9100

# Optional shared secret for bridge authentication
BRIDGE_AUTH_TOKEN = None  # Set to a string to enable, e.g. "my-secret-token"

# Timeout for analysis requests (seconds) -- increase for complex analyses
REQUEST_TIMEOUT = 300
```

### `crewdbg_lib/` -- Bridge Library

Internal library used by `crewdbg_bridge.py`. You generally don't need to modify these unless you're adding new bridge endpoints.

| File | Purpose |
|------|---------|
| `bridge_server.py` | `BaseHTTPServer` subclass, request routing, background thread management |
| `bridge_handlers.py` | One handler function per ImmLib operation, plus the `ROUTE_TABLE` dispatch dict |
| `utils.py` | Address/hex conversion helpers (`addr_to_hex`, `hex_to_addr`, `bytes_to_hex`, etc.) |

## Bridge API Endpoints

The bridge server exposes these endpoints (all POST unless noted):

| Endpoint | Description | Parameters |
|----------|-------------|------------|
| `GET /status` | Health check, current registers | — |
| `/memory/read` | Read bytes from address | `address`, `size` |
| `/memory/write` | Write bytes to address | `address`, `data` (hex) |
| `/memory/search` | Search memory for pattern | `pattern` (hex) |
| `/disassemble` | Disassemble N instructions | `address`, `count` |
| `/disassemble/function` | Disassemble entire function | `address` |
| `/breakpoints/set` | Set breakpoint | `address`, `bp_type` |
| `/breakpoints/list` | List all breakpoints | — |
| `/breakpoints/remove` | Remove breakpoint | `address` |
| `/registers/get` | Get all register values | — |
| `/registers/set` | Set a register | `register`, `value` |
| `/stack/analyze` | Analyze stack entries | `depth` |
| `/heap/analyze` | Analyze heap chunks | — |
| `/seh/chain` | Walk SEH chain | — |
| `/modules/list` | List loaded modules | — |
| `/modules/info` | Module details + sections | `module_name` |
| `/search/instructions` | Search for instructions (ROP) | `pattern`, `module` |
| `/search/strings` | Search for strings | `query`, `module` |
| `/execution/step_into` | Single step into | — |
| `/execution/step_over` | Step over | — |
| `/execution/run` | Continue execution | — |
| `/execution/pause` | Pause execution | — |
| `/eval` | Evaluate expression | `expression` |

All endpoints accept and return JSON. Addresses are hex strings (e.g., `"0x00401000"`).

## Troubleshooting

### Bridge won't start

- **Port in use:** Try a different port: `!crewdbg_bridge start 9200`
- **Import error:** Make sure `crewdbg_lib/` is in the same directory as `crewdbg_bridge.py`
- **Python path:** Check that the PyCommands directory is correct in ImmDbg settings

### "Server not reachable" from `!crewdbg status`

- Make sure the CrewDBG server is running: `crewdbg serve` in a terminal
- Check the server URL in `crewdbg_config.py` (default: `http://127.0.0.1:8000`)
- Check firewall rules if running on separate machines

### Analysis hangs or times out

- Complex analyses (especially exploit development with ROP) can take several minutes
- Increase `REQUEST_TIMEOUT` in `crewdbg_config.py` (default: 300 seconds)
- Check the CrewDBG server terminal for progress output

### Thread safety

ImmLib is not thread-safe. The bridge server serializes all ImmLib calls through a `threading.Lock()`. If you experience crashes, ensure only one bridge server instance is running.

## Adding New Bridge Endpoints

To expose a new ImmLib operation:

1. **Add a handler** in `crewdbg_lib/bridge_handlers.py`:

```python
def handle_my_operation(imm, params):
    """Description of what this does."""
    some_value = imm.someImmLibCall(params["arg"])
    return {"result": some_value}
```

2. **Register the route** in the `ROUTE_TABLE` at the bottom of `bridge_handlers.py`:

```python
ROUTE_TABLE = {
    # ... existing routes ...
    "my/operation": handle_my_operation,
}
```

3. **Create a matching tool** on the Python 3 side (see [docs/tools.md](../docs/tools.md)).

The handler receives the `immlib.Debugger()` instance and a `params` dict parsed from the JSON request body. It must return a JSON-serializable dict.
