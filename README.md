<p align="center">
  <h1 align="center">CrewDBG</h1>
  <p align="center"><strong>AI-powered binary analysis and exploit development for Immunity Debugger and WinDbg</strong></p>
  <p align="center">Built on <a href="https://github.com/crewAIInc/crewAI">crewAI</a></p>
</p>

---

CrewDBG bridges crewAI's multi-agent framework with Windows debuggers, letting you use **natural language prompts** to automate reverse engineering, vulnerability research, exploit development, and malware analysis -- with optional **PDF knowledge bases** for contextual intelligence.

**Supported debuggers:**
- **Immunity Debugger** (x86, Python 2.7 bridge via ImmLib)
- **WinDbg / WinDbg Preview** (x86 and x64, Python 3 bridge via PyKD)

## Highlights

- **27 debugger tools** -- memory, disassembly, breakpoints, registers, stack/heap/SEH, modules, ROP gadget search, execution control, plus WinDbg-specific crash analysis, thread management, symbol resolution, and type dumping
- **5 specialist AI agents** -- Exploit Analyst, Malware Analyst, Vulnerability Researcher, Binary Analyst, ROP Specialist
- **4 crew workflows** -- multi-agent pipelines for exploit dev, malware analysis, vulnerability research, and general analysis
- **PDF knowledge integration** -- feed research papers, API docs, and technique references as context
- **Provider-agnostic LLM** -- works with OpenAI, Anthropic, or any provider crewAI supports
- **Multi-debugger architecture** -- shared agents, crews, and tools with pluggable debugger backends

## Architecture

```
┌───────────────────────────┐
│  Immunity Debugger (x86)  │         ┌───────────────────────────────────┐
│  Bridge: ImmLib / Py 2.7  │──HTTP──>│                                   │
└───────────────────────────┘         │  CrewDBG Server (Python 3.x)      │
                                      │                                   │
┌───────────────────────────┐         │  FastAPI /analyze endpoint         │
│  WinDbg (x86 / x64)      │──HTTP──>│    │                               │
│  Bridge: PyKD / Py 3      │<──HTTP──│  Tools call back into bridge       │
└───────────────────────────┘         │    │                               │
                                      │  Agents + Crews + Knowledge (PDF)  │
                                      └───────────────────────────────────┘
```

A lightweight HTTP bridge runs **inside** the debugger, exposing debugger operations as JSON endpoints. The CrewDBG server runs **outside** as a Python 3 process hosting crewAI agents that call back into the bridge to read memory, disassemble code, set breakpoints, and more.

Both debugger backends implement the **same bridge protocol**, so all agents, crews, knowledge, and tools work identically regardless of which debugger you use.

## Prerequisites

- **Immunity Debugger** or **WinDbg** installed on Windows
- **Python 3.10+** on the same machine (or a reachable host)
- **PyKD** (for WinDbg only): `pip install pykd`
- An **LLM API key** (OpenAI, Anthropic, or any crewAI-supported provider)

## Installation

### 1. Install CrewDBG (Python 3)

```bash
cd crewdbg
pip install -e .
```

### 2a. Immunity Debugger Setup

Copy `immdbg/` contents into Immunity Debugger's PyCommands directory:

```
crewdbg.py            →  C:\...\Immunity Debugger\PyCommands\crewdbg.py
crewdbg_bridge.py     →  ...\PyCommands\crewdbg_bridge.py
crewdbg_config.py     →  ...\PyCommands\crewdbg_config.py
crewdbg_lib\           →  ...\PyCommands\crewdbg_lib\   (entire folder)
```

### 2b. WinDbg Setup

Copy `windbg/` contents to a tools directory and load PyKD:

```
crewdbg_windbg.py     →  C:\tools\crewdbg\crewdbg_windbg.py
crewdbg_bridge.py     →  C:\tools\crewdbg\crewdbg_bridge.py
crewdbg_config.py     →  C:\tools\crewdbg\crewdbg_config.py
crewdbg_lib\           →  C:\tools\crewdbg\crewdbg_lib\   (entire folder)
```

In WinDbg: `.load pykd`

### 3. Set your API key

```bash
export OPENAI_API_KEY="sk-..."
# or
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Quick Start

**Terminal:**

```bash
crewdbg serve
```

**Immunity Debugger:**

```
!crewdbg_bridge start
!crewdbg analyze Find the buffer overflow and suggest an exploit strategy
```

**WinDbg:**

```
.load pykd
!py C:\tools\crewdbg\crewdbg_bridge.py start
!py C:\tools\crewdbg\crewdbg_windbg.py analyze Find the buffer overflow and suggest an exploit strategy
```

## Usage

### Commands

| Debugger | Bridge Start | Analysis |
|----------|-------------|----------|
| **ImmDbg** | `!crewdbg_bridge start` | `!crewdbg analyze <prompt>` |
| **WinDbg** | `!py crewdbg_bridge.py start` | `!py crewdbg_windbg.py analyze <prompt>` |

### Analysis Types

| Command | Crew | Pipeline |
|---------|------|----------|
| `analyze <prompt>` | General | Single agent, all tools, prompt-driven |
| `exploit <prompt>` | Exploit Dev | 4 agents: recon → vuln → exploit → ROP |
| `malware <prompt>` | Malware | 2 agents: binary recon → behavior analysis |
| `vuln <prompt>` | Vulnerability | 2 agents: recon → vulnerability classification |
| `status` | — | Check server and bridge connectivity |

### Example Prompts

```
exploit EIP is 0x41414141 after sending 3000 A's. Build a working exploit with DEP bypass.
malware Trace API calls and identify C2 communication endpoints.
vuln Characterize the crash at current EIP. Is this exploitable?
analyze List all non-ASLR modules and search for JMP ESP gadgets.
```

### REST API

```bash
# Check status
curl http://localhost:8000/status

# Run analysis
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Find ROP gadgets for DEP bypass", "crew_type": "exploit"}'

# Upload PDF knowledge
curl -X POST http://localhost:8000/knowledge/upload \
  -F "files=@rop_techniques.pdf"
```

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/status` | Server health + bridge connectivity |
| `POST` | `/analyze` | Run an analysis crew |
| `POST` | `/knowledge/upload` | Upload PDFs as knowledge |
| `GET` | `/knowledge/list` | List loaded PDFs |
| `DELETE` | `/knowledge/clear` | Clear all knowledge |

## PDF Knowledge

Feed research papers, API docs, and exploit technique references to your agents:

```bash
curl -X POST http://localhost:8000/knowledge/upload \
  -F "files=@windows_api_reference.pdf" \
  -F "files=@heap_exploitation.pdf"
```

Agents automatically query the knowledge base during analysis using RAG (Retrieval-Augmented Generation).

## Agents

| Agent | Specialty | Key Tools |
|-------|-----------|-----------|
| **Binary Analyst** | Structure mapping, RE | Disasm, Modules, Strings, Memory |
| **Exploit Analyst** | Exploit construction | Memory, Stack, SEH, Gadgets, Breakpoints |
| **Vuln Researcher** | Bug classification | Memory, Stack, Heap, Disasm |
| **Malware Analyst** | Behavior tracing | Breakpoints, Execution, API trace |
| **ROP Specialist** | Gadget chain building | SearchInstructions, Modules, Memory |

## Tools

### Standard Tools (22 -- both debuggers)

| Category | Tools |
|----------|-------|
| **Memory** | ReadMemory, WriteMemory, SearchMemory |
| **Disassembly** | Disassemble, DisassembleFunction |
| **Breakpoints** | SetBreakpoint, ListBreakpoints, RemoveBreakpoint |
| **Registers** | GetRegisters, SetRegister |
| **Stack/Heap/SEH** | AnalyzeStack, AnalyzeHeap, GetSEHChain |
| **Modules** | ListModules, GetModuleInfo |
| **Search** | SearchInstructions (ROP), SearchStrings |
| **Execution** | StepInto, StepOver, Run, Pause |
| **Expression** | EvalExpression |

### WinDbg-Specific Tools (5)

| Tool | WinDbg Command | Description |
|------|---------------|-------------|
| **CrashAnalysis** | `!analyze -v` | Automated crash triage and exploitability assessment |
| **ListThreads** | `~*` | List all threads with status |
| **SwitchThread** | `~Ns` | Switch debugger context to a thread |
| **ResolveSymbol** | `ln` | Resolve address to nearest symbol |
| **DumpType** | `dt` | Dump typed structures (e.g., `_EPROCESS`, `_TEB`) |

## Configuration

Edit `crewdbg/src/crewdbg/config/settings.yaml`:

```yaml
bridge:
  host: "127.0.0.1"
  port: 9100
  timeout: 30

server:
  host: "0.0.0.0"
  port: 8000

llm:
  model: "gpt-4o"        # Any crewAI-supported model

knowledge:
  chunk_size: 4000
  chunk_overlap: 200

embedder:
  provider: "openai"
  config:
    model: "text-embedding-3-small"
```

Override with environment variables: `CREWDBG_MODEL`, `CREWDBG_BRIDGE_HOST`, `CREWDBG_BRIDGE_PORT`, `CREWDBG_HOST`, `CREWDBG_PORT`.

## Project Structure

```
crewdbg/
├── pyproject.toml                  # Package config
├── README.md                       # Detailed project README
├── DEVELOPMENT.md                  # Developer guide
├── docs/
│   ├── tools.md                    # Full tools API reference
│   ├── agents-and-crews.md         # Agent roles + crew pipelines
│   └── knowledge.md                # PDF/RAG integration guide
├── src/crewdbg/                    # Shared Python 3 package
│   ├── tools/                      # 27 debugger tools
│   ├── agents/                     # 5 agent factories
│   ├── crews/                      # 4 crew workflows
│   ├── knowledge/                  # PDF knowledge manager
│   ├── config/                     # YAML configs
│   ├── server.py                   # FastAPI server
│   └── cli.py                      # CLI (crewdbg serve/status)
├── immdbg/                         # Immunity Debugger backend (Python 2.7)
│   ├── crewdbg.py                  # !crewdbg PyCommand
│   ├── crewdbg_bridge.py           # !crewdbg_bridge PyCommand
│   └── crewdbg_lib/                # ImmLib bridge server + handlers
├── windbg/                         # WinDbg backend (Python 3 + PyKD)
│   ├── crewdbg_windbg.py           # Analysis command script
│   ├── crewdbg_bridge.py           # Bridge start/stop script
│   └── crewdbg_lib/                # PyKD bridge server + handlers + wrapper
└── tests/
```

## Documentation

| Document | Description |
|----------|-------------|
| [crewdbg/DEVELOPMENT.md](crewdbg/DEVELOPMENT.md) | How to add tools, agents, crews, and knowledge sources |
| [crewdbg/docs/tools.md](crewdbg/docs/tools.md) | Complete API reference for all 27 tools |
| [crewdbg/docs/agents-and-crews.md](crewdbg/docs/agents-and-crews.md) | Agent roles, crew pipelines, customization |
| [crewdbg/docs/knowledge.md](crewdbg/docs/knowledge.md) | PDF knowledge integration and RAG config |
| [crewdbg/immdbg/README.md](crewdbg/immdbg/README.md) | ImmDbg setup, bridge API reference, troubleshooting |
| [crewdbg/windbg/README.md](crewdbg/windbg/README.md) | WinDbg setup, PyKD installation, bonus endpoints |

## Debugger Backend Comparison

| Feature | Immunity Debugger | WinDbg |
|---------|-------------------|--------|
| **Architecture** | x86 only | x86 and x64 |
| **Bridge language** | Python 2.7 | Python 3.10+ |
| **Debugger API** | ImmLib | PyKD |
| **Standard endpoints** | 23 | 23 |
| **Bonus endpoints** | 0 | 5 (crash analysis, threads, symbols, types) |
| **Total tools** | 22 | 27 |
| **Kernel debugging** | No | Possible (future) |

## License

MIT
