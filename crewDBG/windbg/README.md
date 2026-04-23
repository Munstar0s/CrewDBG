# CrewDBG - WinDbg Backend

This directory contains the WinDbg components that run **inside** WinDbg via PyKD. They provide:

1. A **bridge server** that exposes WinDbg operations as a REST API
2. **Command scripts** for interacting with CrewDBG from the WinDbg command bar

## Prerequisites

- **WinDbg** or **WinDbg Preview** (Windows 10/11)
- **Python 3.10+** installed and in PATH
- **PyKD** -- Python extension for WinDbg
  ```
  pip install pykd
  ```
- PyKD WinDbg extension DLL loaded: `.load pykd` in WinDbg

## Installation

### 1. Install PyKD

```bash
pip install pykd
```

### 2. Copy CrewDBG scripts

Copy this directory's contents to a location accessible from WinDbg:

```
windbg/
  crewdbg_windbg.py          →  C:\tools\crewdbg\crewdbg_windbg.py
  crewdbg_bridge.py          →  C:\tools\crewdbg\crewdbg_bridge.py
  crewdbg_config.py          →  C:\tools\crewdbg\crewdbg_config.py
  crewdbg_lib\               →  C:\tools\crewdbg\crewdbg_lib\  (entire folder)
```

### 3. Load PyKD in WinDbg

```
.load pykd
```

## Usage

### Bridge Commands

```
!py C:\tools\crewdbg\crewdbg_bridge.py start [port]    # Start bridge (default: 9100)
!py C:\tools\crewdbg\crewdbg_bridge.py stop             # Stop bridge
!py C:\tools\crewdbg\crewdbg_bridge.py status            # Check status
```

### Analysis Commands

```
!py C:\tools\crewdbg\crewdbg_windbg.py analyze Find the vulnerability in this crash
!py C:\tools\crewdbg\crewdbg_windbg.py exploit Build ROP chain for DEP bypass
!py C:\tools\crewdbg\crewdbg_windbg.py malware Trace API calls and find C2 endpoints
!py C:\tools\crewdbg\crewdbg_windbg.py vuln Classify this crash and assess exploitability
!py C:\tools\crewdbg\crewdbg_windbg.py status
```

### Shorter commands with aliases

Add to your WinDbg workspace or `.ntsd` init script:

```
as /c crewdbg !py C:\tools\crewdbg\crewdbg_windbg.py
as /c crewdbg_bridge !py C:\tools\crewdbg\crewdbg_bridge.py
```

Then use:
```
crewdbg_bridge start
crewdbg analyze What is this function doing?
```

## Files

| File | Purpose |
|------|---------|
| `crewdbg_bridge.py` | Start/stop the HTTP bridge server |
| `crewdbg_windbg.py` | Submit analysis requests to CrewDBG server |
| `crewdbg_config.py` | Configuration (server URL, bridge port, auth token) |
| `crewdbg_lib/bridge_server.py` | Python 3 HTTP server hosting the bridge |
| `crewdbg_lib/bridge_handlers.py` | 28 endpoint handlers (23 standard + 5 WinDbg-specific) |
| `crewdbg_lib/windbg_wrapper.py` | Abstraction layer over PyKD API |
| `crewdbg_lib/utils.py` | Address/hex conversion, command output parsing |

## Bridge API Endpoints

### Standard Endpoints (shared with ImmDbg backend)

All 23 endpoints from the ImmDbg backend are supported with identical JSON contracts:

`/status`, `/memory/read`, `/memory/write`, `/memory/search`, `/disassemble`, `/disassemble/function`, `/breakpoints/set`, `/breakpoints/list`, `/breakpoints/remove`, `/registers/get`, `/registers/set`, `/stack/analyze`, `/heap/analyze`, `/seh/chain`, `/modules/list`, `/modules/info`, `/search/instructions`, `/search/strings`, `/execution/step_into`, `/execution/step_over`, `/execution/run`, `/execution/pause`, `/eval`

### WinDbg-Specific Bonus Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /analyze/crash` | Run `!analyze -v` -- WinDbg's automated crash triage |
| `POST /threads/list` | List all threads (`~*`) |
| `POST /threads/switch` | Switch to thread by ID (`~Ns`) |
| `POST /symbols/resolve` | Resolve address to symbol (`ln`) |
| `POST /types/dump` | Dump typed structure (`dt`) |

## Key Differences from ImmDbg Backend

| Feature | ImmDbg | WinDbg |
|---------|--------|--------|
| Python version | 2.7 (inside ImmDbg) | 3.10+ (via PyKD) |
| Architecture | x86 only | x86 and x64 |
| HTTP server | `BaseHTTPServer` | `http.server` |
| Debugger API | ImmLib | PyKD |
| Step into | `imm.stepIn()` | `pykd.trace()` |
| Step over | `imm.stepOver()` | `pykd.step()` |
| SEH chain | `imm.getSehChain()` | `!exchain` output parsing |
| Heap analysis | `imm.getHeap()` | `!heap -s` output parsing |
| Bonus features | None | `!analyze -v`, threads, symbols, type dumping |

## Architecture Support

The WinDbg backend automatically detects 32-bit vs 64-bit targets:

- **Register names**: Uses RAX/RBX/RIP on x64, EAX/EBX/EIP on x86
- **Address formatting**: 16-digit hex on x64, 8-digit on x86
- **Stack analysis**: Uses correct pointer size (4 vs 8 bytes)
- **SEH chain**: Linked-list walk on x86, `!exchain` on x64

## Troubleshooting

### "pykd not found"

Make sure PyKD is installed for the correct Python version and bitness:
- 64-bit WinDbg needs 64-bit Python + PyKD
- 32-bit WinDbg needs 32-bit Python + PyKD

```bash
pip install pykd
```

### ".load pykd" fails

Download the PyKD WinDbg extension DLL from the PyKD releases and place it in your WinDbg extensions directory.

### Bridge won't start

- **Port conflict**: Try a different port: `!py crewdbg_bridge.py start 9200`
- **Import error**: Ensure `crewdbg_lib/` is in the same directory as the scripts
- **Python path**: Add the script directory to `sys.path` if needed

### Command output parsing errors

Some handlers parse WinDbg text output (`!heap`, `!exchain`, `lm`, `bl`). If parsing fails:
- Try updating WinDbg to the latest version
- Check if the debugger is in the correct state (paused, not running)
- Report the issue with the raw command output

### Thread safety

PyKD operations must execute on the thread that initialized PyKD. The bridge server serializes all calls through a `threading.Lock()`. If you experience issues, ensure only one bridge instance is running.

## Adding New Endpoints

1. Add a method to `crewdbg_lib/windbg_wrapper.py`
2. Add a handler in `crewdbg_lib/bridge_handlers.py`
3. Register in the `ROUTE_TABLE` dict
4. Create a matching tool in `src/crewdbg/tools/` (see [DEVELOPMENT.md](../DEVELOPMENT.md))
