# CrewDBG

AI-powered binary analysis and exploit development for [Immunity Debugger](https://www.immunityinc.com/products/debugger/) and [WinDbg](https://learn.microsoft.com/en-us/windows-hardware/drivers/debugger/), built on [crewAI](https://github.com/crewAIInc/crewAI).

CrewDBG bridges crewAI's multi-agent framework with Windows debuggers, letting you use natural language prompts to automate reverse engineering, vulnerability research, exploit development, and malware analysis -- with optional PDF knowledge bases for contextual intelligence.

**Supported debuggers:**
- **Immunity Debugger** -- x86, Python 2.7 bridge via ImmLib
- **WinDbg / WinDbg Preview** -- x86 and x64, Python 3 bridge via PyKD

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
  - [From Immunity Debugger](#from-immunity-debugger)
  - [From the API Server](#from-the-api-server)
  - [Loading PDF Knowledge](#loading-pdf-knowledge)
- [Configuration](#configuration)
- [Project Structure](#project-structure)
- [Further Documentation](#further-documentation)
- [License](#license)

## Architecture

CrewDBG uses a **dual HTTP bridge** to connect the debugger with the crewAI backend:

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

**How it works:**

1. A lightweight HTTP bridge runs **inside** the debugger, exposing debugger operations (read memory, disassemble, set breakpoints, etc.) as JSON endpoints.
2. The CrewDBG server runs **outside** as a separate Python 3 process. It hosts crewAI agents that accept prompts, reason about them, and call back into the bridge to interact with the debugger.
3. Both backends implement the **same bridge protocol**, so all agents, crews, and knowledge work identically regardless of which debugger you use.
4. Commands let you control everything from the debugger command bar.

## Prerequisites

- **Immunity Debugger** or **WinDbg / WinDbg Preview** installed on Windows
- **Python 3.10+** on the same machine (or a reachable network host)
- **PyKD** (WinDbg only): `pip install pykd`
- An **LLM API key** (OpenAI, Anthropic, or any provider crewAI supports)

## Installation

### 1. Install the CrewDBG Python 3 package

```bash
cd crewdbg
pip install -e .
```

Or with dev dependencies (for running tests):

```bash
pip install -e ".[dev]"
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

Install PyKD and copy `windbg/` contents to a tools directory:

```bash
pip install pykd
```

```
crewdbg_windbg.py     →  C:\tools\crewdbg\crewdbg_windbg.py
crewdbg_bridge.py     →  C:\tools\crewdbg\crewdbg_bridge.py
crewdbg_config.py     →  C:\tools\crewdbg\crewdbg_config.py
crewdbg_lib\           →  C:\tools\crewdbg\crewdbg_lib\   (entire folder)
```

In WinDbg: `.load pykd`

### 3. Set your LLM API key

```bash
# OpenAI (default)
export OPENAI_API_KEY="sk-..."

# Or Anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Quick Start

**Terminal (Python 3):**

```bash
crewdbg serve
```

This starts the FastAPI server on `http://0.0.0.0:8000`.

**Immunity Debugger:**

```
!crewdbg_bridge start
!crewdbg analyze Find the buffer overflow in the current function and suggest exploit strategy
!crewdbg exploit Build a ROP chain to bypass DEP using non-ASLR modules
```

**WinDbg:**

```
.load pykd
!py C:\tools\crewdbg\crewdbg_bridge.py start
!py C:\tools\crewdbg\crewdbg_windbg.py analyze Find the buffer overflow and suggest exploit strategy
!py C:\tools\crewdbg\crewdbg_windbg.py exploit Build a ROP chain to bypass DEP
```

## Usage

### From Immunity Debugger

#### Bridge Commands

| Command | Description |
|---------|-------------|
| `!crewdbg_bridge start [port]` | Start the bridge server (default: port 9100) |
| `!crewdbg_bridge stop` | Stop the bridge server |
| `!crewdbg_bridge status` | Check if the bridge is running |

#### Analysis Commands

| Command | Crew Used | Description |
|---------|-----------|-------------|
| `!crewdbg analyze <prompt>` | General | Single agent with all tools, prompt-driven |
| `!crewdbg exploit <prompt>` | Exploit Dev | 4-agent pipeline: recon → vuln analysis → exploit → ROP |
| `!crewdbg malware <prompt>` | Malware | 2-agent pipeline: binary recon → behavior analysis |
| `!crewdbg vuln <prompt>` | Vulnerability | 2-agent pipeline: recon → vulnerability characterization |
| `!crewdbg status` | — | Check server and bridge connectivity |

The PyCommand automatically captures current debugger context (registers, EIP, current module) and sends it alongside your prompt.

### From the API Server

You can also interact with CrewDBG directly via HTTP:

```bash
# Check status
curl http://localhost:8000/status

# Submit an analysis
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Analyze the SEH chain and find a handler we can overwrite",
    "crew_type": "exploit",
    "context": {"eip": "0x41414141", "esp": "0x0019FA00"}
  }'
```

**API Endpoints:**

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/status` | Server health + bridge connectivity |
| `POST` | `/analyze` | Run an analysis crew |
| `POST` | `/knowledge/upload` | Upload PDF files as knowledge |
| `GET` | `/knowledge/list` | List loaded knowledge PDFs |
| `DELETE` | `/knowledge/clear` | Clear all uploaded knowledge |

### Loading PDF Knowledge

CrewDBG supports PDF files as knowledge bases. Agents automatically query them for relevant context during analysis. Use cases include:

- Vulnerability research papers
- Windows API documentation
- Exploit technique references (e.g., ROP tutorials, heap exploitation guides)
- Target application documentation

**Upload via API:**

```bash
curl -X POST http://localhost:8000/knowledge/upload \
  -F "files=@windows_internals.pdf" \
  -F "files=@rop_techniques.pdf"
```

**Specify in analysis request:**

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Find ROP gadgets for VirtualProtect call",
    "crew_type": "exploit",
    "pdf_paths": ["/path/to/dep_bypass_techniques.pdf"]
  }'
```

See [docs/knowledge.md](docs/knowledge.md) for details on how knowledge is chunked, embedded, and queried.

## Configuration

### Settings File

Edit `src/crewdbg/config/settings.yaml`:

```yaml
bridge:
  host: "127.0.0.1"      # Bridge server host
  port: 9100              # Bridge server port
  timeout: 30             # Request timeout (seconds)

server:
  host: "0.0.0.0"        # API server bind address
  port: 8000              # API server port

llm:
  model: "gpt-4o"         # Any model crewAI supports

knowledge:
  storage_path: "./knowledge_db"
  chunk_size: 4000        # Characters per chunk
  chunk_overlap: 200      # Overlap between chunks

embedder:
  provider: "openai"
  config:
    model: "text-embedding-3-small"
```

### Environment Variables

Environment variables override settings.yaml:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key | — |
| `ANTHROPIC_API_KEY` | Anthropic API key | — |
| `CREWDBG_BRIDGE_HOST` | Bridge server host | `127.0.0.1` |
| `CREWDBG_BRIDGE_PORT` | Bridge server port | `9100` |
| `CREWDBG_MODEL` | LLM model name | `gpt-4o` |
| `CREWDBG_HOST` | API server host | `0.0.0.0` |
| `CREWDBG_PORT` | API server port | `8000` |

### ImmDbg-Side Config

Edit `immdbg/crewdbg_config.py` to change the CrewDBG server URL or bridge port on the debugger side.

### Bridge Authentication

For optional security, set a shared token in both `crewdbg_config.py` (ImmDbg side) and pass it to the `BridgeClient` (server side). The bridge validates it via the `X-Bridge-Token` HTTP header.

## Project Structure

```
crewdbg/
├── pyproject.toml                          # Package metadata and dependencies
├── README.md                               # This file
├── DEVELOPMENT.md                          # Developer/contributor guide
│
├── docs/
│   ├── tools.md                            # Tools API reference
│   ├── agents-and-crews.md                 # Agents and crew workflows guide
│   └── knowledge.md                        # PDF knowledge integration guide
│
├── src/crewdbg/                            # Shared Python 3 package
│   ├── config/
│   │   ├── agents.yaml                     # Agent role/goal/backstory definitions
│   │   ├── tasks.yaml                      # Task description templates
│   │   └── settings.yaml                   # Runtime configuration
│   │
│   ├── tools/                              # 27 debugger tools via HTTP bridge
│   │   ├── bridge_client.py                # HTTP client for the debugger bridge
│   │   ├── memory_tools.py                 # ReadMemory, WriteMemory, SearchMemory
│   │   ├── disassembly_tools.py            # Disassemble, DisassembleFunction
│   │   ├── breakpoint_tools.py             # Set/List/Remove breakpoints
│   │   ├── register_tools.py              # Get/Set registers
│   │   ├── stack_heap_tools.py            # Stack, heap, SEH chain analysis
│   │   ├── module_tools.py                # List modules, module info
│   │   ├── search_tools.py                # ROP gadget search, string search
│   │   ├── execution_tools.py             # Step into/over, run, pause
│   │   ├── eval_tools.py                  # Debugger expression evaluation
│   │   └── crash_analysis_tools.py        # WinDbg-specific: crash, threads, symbols, types
│   │
│   ├── agents/                             # Agent factory classes
│   │   ├── exploit_analyst.py              # Exploit development specialist
│   │   ├── malware_analyst.py              # Malware behavior analysis
│   │   ├── vuln_researcher.py              # Vulnerability research
│   │   ├── binary_analyst.py               # Binary structure / RE
│   │   └── rop_specialist.py               # ROP chain construction
│   │
│   ├── crews/                              # Multi-agent workflows
│   │   ├── exploit_dev_crew.py             # 4-agent exploit development pipeline
│   │   ├── malware_analysis_crew.py        # 2-agent malware analysis pipeline
│   │   ├── vuln_analysis_crew.py           # 2-agent vulnerability analysis pipeline
│   │   └── general_analysis_crew.py        # Single agent, all tools, prompt-driven
│   │
│   ├── knowledge/
│   │   └── manager.py                      # PDF loading, caching, embedding
│   │
│   ├── server.py                           # FastAPI application
│   └── cli.py                              # CLI entry point (crewdbg serve/status)
│
├── immdbg/                                 # Immunity Debugger backend (Python 2.7)
│   ├── crewdbg.py                          # PyCommand: !crewdbg
│   ├── crewdbg_bridge.py                   # PyCommand: !crewdbg_bridge
│   └── crewdbg_lib/                        # ImmLib bridge server + handlers
│
├── windbg/                                 # WinDbg backend (Python 3 + PyKD)
│   ├── crewdbg_windbg.py                   # Analysis command script
│   ├── crewdbg_bridge.py                   # Bridge start/stop script
│   └── crewdbg_lib/                        # PyKD bridge server + handlers + wrapper
│
└── tests/                                  # Test suite
```

## Further Documentation

| Document | Description |
|----------|-------------|
| [DEVELOPMENT.md](DEVELOPMENT.md) | How to modify, extend, and test CrewDBG |
| [docs/tools.md](docs/tools.md) | Complete API reference for all 27 debugger tools |
| [docs/agents-and-crews.md](docs/agents-and-crews.md) | Agent roles, crew workflows, and how to create custom ones |
| [docs/knowledge.md](docs/knowledge.md) | PDF knowledge integration, embeddings, and RAG configuration |
| [immdbg/README.md](immdbg/README.md) | ImmDbg setup, bridge internals, and troubleshooting |
| [windbg/README.md](windbg/README.md) | WinDbg setup, PyKD installation, bonus endpoints |

## License

MIT
