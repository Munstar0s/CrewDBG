# CrewDBG Tools API Reference

CrewDBG provides 22 tools that wrap Immunity Debugger's ImmLib API. Each tool extends crewAI's `BaseTool` class and communicates with the debugger via the HTTP bridge.

## Table of Contents

- [How Tools Work](#how-tools-work)
- [Memory Tools](#memory-tools)
- [Disassembly Tools](#disassembly-tools)
- [Breakpoint Tools](#breakpoint-tools)
- [Register Tools](#register-tools)
- [Stack, Heap, and SEH Tools](#stack-heap-and-seh-tools)
- [Module Tools](#module-tools)
- [Search Tools](#search-tools)
- [Execution Control Tools](#execution-control-tools)
- [Expression Evaluation](#expression-evaluation)
- [Tool Utilities](#tool-utilities)

## How Tools Work

Every tool follows the same pattern:

1. Agent decides to use the tool based on its `description`
2. crewAI validates the input against `args_schema` (a Pydantic model)
3. `_run()` is called, which sends an HTTP POST to the bridge server
4. The bridge translates the request into ImmLib API calls inside Immunity Debugger
5. The result is formatted as human-readable text and returned to the agent

All tools require a `BridgeClient` instance at construction:

```python
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.tools.memory_tools import ReadMemoryTool

client = BridgeClient(host="127.0.0.1", port=9100)
tool = ReadMemoryTool(bridge_client=client)
result = tool._run(address="0x00401000", size=64)
```

### Instantiating all tools at once

```python
from crewdbg.tools import create_all_tools
from crewdbg.tools.bridge_client import BridgeClient

client = BridgeClient()
all_tools = create_all_tools(client)  # Returns list of 22 tool instances
```

---

## Memory Tools

**Source:** `src/crewdbg/tools/memory_tools.py`

### ReadMemoryTool

Read raw bytes from a memory address.

| Property | Value |
|----------|-------|
| **Name** | `immdbg_read_memory` |
| **Bridge endpoint** | `/memory/read` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `address` | str | Yes | — | Memory address in hex (e.g., `"0x7FFE0300"`) |
| `size` | int | No | 256 | Number of bytes to read (max 4096) |

**Output:** Hex dump with ASCII representation, formatted like:

```
0x00401000  4D 5A 90 00 03 00 00 00  04 00 00 00 FF FF 00 00  MZ..............
0x00401010  B8 00 00 00 00 00 00 00  40 00 00 00 00 00 00 00  ........@.......
```

### WriteMemoryTool

Write bytes to a memory address.

| Property | Value |
|----------|-------|
| **Name** | `immdbg_write_memory` |
| **Bridge endpoint** | `/memory/write` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `address` | str | Yes | Memory address in hex |
| `data` | str | Yes | Hex-encoded bytes (e.g., `"90909090"` for NOPs) |

**Output:** Confirmation with bytes written count.

### SearchMemoryTool

Search process memory for a byte pattern.

| Property | Value |
|----------|-------|
| **Name** | `immdbg_search_memory` |
| **Bridge endpoint** | `/memory/search` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `pattern` | str | Yes | Hex byte pattern (e.g., `"FF154142"`) |

**Output:** List of addresses where the pattern was found (capped at 50).

---

## Disassembly Tools

**Source:** `src/crewdbg/tools/disassembly_tools.py`

### DisassembleTool

Disassemble instructions at a given address.

| Property | Value |
|----------|-------|
| **Name** | `immdbg_disassemble` |
| **Bridge endpoint** | `/disassemble` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `address` | str | Yes | — | Start address in hex |
| `count` | int | No | 20 | Number of instructions (max 200) |

**Output:** Formatted disassembly listing:

```
Disassembly at 0x00401000 (20 instructions):
0x00401000  55                    PUSH EBP
0x00401001  8BEC                  MOV EBP,ESP
0x00401003  83EC10                SUB ESP,10
```

### DisassembleFunctionTool

Disassemble an entire function.

| Property | Value |
|----------|-------|
| **Name** | `immdbg_disassemble_function` |
| **Bridge endpoint** | `/disassemble/function` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `address` | str | Yes | Any address within the target function |

**Output:** Full function disassembly with function name, covering all basic blocks.

---

## Breakpoint Tools

**Source:** `src/crewdbg/tools/breakpoint_tools.py`

### SetBreakpointTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_set_breakpoint` |
| **Bridge endpoint** | `/breakpoints/set` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `address` | str | Yes | — | Address for the breakpoint |
| `bp_type` | str | No | `"soft"` | Type: `"soft"`, `"hard"`, or `"memory"` |

### ListBreakpointsTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_list_breakpoints` |
| **Bridge endpoint** | `/breakpoints/list` |

**Parameters:** None.

**Output:** List of all active breakpoint addresses.

### RemoveBreakpointTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_remove_breakpoint` |
| **Bridge endpoint** | `/breakpoints/remove` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `address` | str | Yes | Address of breakpoint to remove |

---

## Register Tools

**Source:** `src/crewdbg/tools/register_tools.py`

### GetRegistersTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_get_registers` |
| **Bridge endpoint** | `/registers/get` |

**Parameters:** None.

**Output:** All CPU registers in organized groups:

```
CPU Registers:
  EAX = 0x00000001
  EBX = 0x00000000
  ECX = 0x7FFE0300
  ...
  EIP = 0x00401000
  ESP = 0x0019FA00
```

### SetRegisterTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_set_register` |
| **Bridge endpoint** | `/registers/set` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `register` | str | Yes | Register name (e.g., `"EAX"`, `"EIP"`) |
| `value` | str | Yes | Value in hex (e.g., `"0x41414141"`) |

---

## Stack, Heap, and SEH Tools

**Source:** `src/crewdbg/tools/stack_heap_tools.py`

### AnalyzeStackTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_analyze_stack` |
| **Bridge endpoint** | `/stack/analyze` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `depth` | int | No | 64 | Number of DWORD stack entries (max 256) |

**Output:** Stack dump with module annotations:

```
Stack at ESP=0x0019FA00 (64 entries):
Offset     Address        Value          Module
-------------------------------------------------------
+0x0000    0x0019FA00     0x00401234     target.exe
+0x0004    0x0019FA04     0x7FFE0300     ntdll.dll
```

### AnalyzeHeapTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_analyze_heap` |
| **Bridge endpoint** | `/heap/analyze` |

**Parameters:** None.

**Output:** Heap overview with chunks (addresses, sizes, flags) for each heap in the process.

### GetSEHChainTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_get_seh_chain` |
| **Bridge endpoint** | `/seh/chain` |

**Parameters:** None.

**Output:** SEH chain with handler addresses, modules, and SafeSEH status:

```
SEH Chain (3 entries):
  #    Handler        Next           Module               SafeSEH
  ------------------------------------------------------------
  0    0x00401500     0x0019FFE4     target.exe           False
  1    0x7C839AA8     0x0019FFF0     kernel32.dll         True
  2    0xFFFFFFFF     0xFFFFFFFF     N/A                  N/A
```

This is critical for SEH-based exploit development. Agents look for handlers in non-SafeSEH modules.

---

## Module Tools

**Source:** `src/crewdbg/tools/module_tools.py`

### ListModulesTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_list_modules` |
| **Bridge endpoint** | `/modules/list` |

**Parameters:** None.

**Output:** All loaded modules with protection status:

```
Loaded modules (15):
  Name                      Base           Size       ASLR   DEP    SafeSEH  Rebase
  ----------------------------------------------------------------------------------
  target.exe                0x00400000     65536      False  False  False    False
  essfunc.dll               0x62500000     32768      False  False  False    False
  kernel32.dll              0x7C800000     983040     True   True   True     True
```

Agents use this to identify non-ASLR/non-SafeSEH modules for gadget searches.

### GetModuleInfoTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_get_module_info` |
| **Bridge endpoint** | `/modules/info` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `module_name` | str | Yes | Module name (e.g., `"kernel32.dll"`) |

**Output:** Detailed module info including file path, sections, and protection flags.

---

## Search Tools

**Source:** `src/crewdbg/tools/search_tools.py`

### SearchInstructionsTool

Search for instruction sequences (ROP gadgets).

| Property | Value |
|----------|-------|
| **Name** | `immdbg_search_instructions` |
| **Bridge endpoint** | `/search/instructions` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `pattern` | str | Yes | — | Instruction pattern (e.g., `"POP EAX # RET"`, `"JMP ESP"`) |
| `module` | str | No | `""` | Module to search in. Empty = all non-ASLR modules |

**Output:** Matching addresses with instructions (capped at 100):

```
Found 23 matches for 'JMP ESP':
  [essfunc.dll] 0x625011AF  JMP ESP
  [essfunc.dll] 0x625011BB  JMP ESP
```

This is the primary tool for ROP chain construction. The ROP Specialist agent uses it extensively.

### SearchStringsTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_search_strings` |
| **Bridge endpoint** | `/search/strings` |

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `query` | str | Yes | — | String to search for |
| `module` | str | No | `""` | Module to search in. Empty = all memory |

---

## Execution Control Tools

**Source:** `src/crewdbg/tools/execution_tools.py`

### StepIntoTool

| **Name** | `immdbg_step_into` |
|----------|---------------------|

Single-step one instruction, following into function calls. Returns new EIP.

### StepOverTool

| **Name** | `immdbg_step_over` |
|----------|---------------------|

Step over one instruction (execute calls without entering). Returns new EIP.

### RunTool

| **Name** | `immdbg_run` |
|----------|---------------|

Continue execution until next breakpoint or exception.

### PauseTool

| **Name** | `immdbg_pause` |
|----------|-----------------|

Pause execution. Returns EIP where execution stopped.

**Parameters:** All execution tools take no parameters.

---

## Expression Evaluation

**Source:** `src/crewdbg/tools/eval_tools.py`

### EvalExpressionTool

| Property | Value |
|----------|-------|
| **Name** | `immdbg_eval_expression` |
| **Bridge endpoint** | `/eval` |

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `expression` | str | Yes | Debugger expression |

**Supported expression syntax:**

- Register names: `EAX`, `ESP`, `EIP`
- Module.function: `kernel32.CreateFileA`
- Memory dereference: `[ESP+4]`
- Arithmetic: `EAX+0x10`, `ESP-0x20`

**Output:** Expression and its evaluated value.

---

## Tool Utilities

### BridgeClient

**Source:** `src/crewdbg/tools/bridge_client.py`

The shared HTTP client used by all tools.

```python
from crewdbg.tools.bridge_client import BridgeClient

client = BridgeClient(
    host="127.0.0.1",    # Bridge server host
    port=9100,            # Bridge server port
    timeout=30.0,         # Request timeout (seconds)
    auth_token=None,      # Optional authentication token
)

# Check connectivity
client.is_connected()     # Returns True/False

# Get debugger status
client.status()           # Returns dict with registers, EIP

# Call any bridge endpoint
client.call("memory/read", {"address": "0x00401000", "size": 64})
```

### create_all_tools()

**Source:** `src/crewdbg/tools/__init__.py`

Convenience function to instantiate all 22 tools:

```python
from crewdbg.tools import create_all_tools, ALL_TOOLS_CLASSES

tools = create_all_tools(bridge_client)      # List of 22 tool instances
print(len(ALL_TOOLS_CLASSES))                # 22
```
