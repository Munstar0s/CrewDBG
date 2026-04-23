# CrewDBG Development Guide

This guide covers how to modify, extend, and test CrewDBG.

## Table of Contents

- [Development Setup](#development-setup)
- [Code Architecture](#code-architecture)
- [Adding a New Tool](#adding-a-new-tool)
- [Adding a New Agent](#adding-a-new-agent)
- [Adding a New Crew Workflow](#adding-a-new-crew-workflow)
- [Adding a New Knowledge Source Type](#adding-a-new-knowledge-source-type)
- [Modifying the Bridge](#modifying-the-bridge)
- [Testing](#testing)
- [Common Patterns](#common-patterns)

## Development Setup

```bash
# Clone and install in development mode
cd crewdbg
pip install -e ".[dev]"

# Set your API key
export OPENAI_API_KEY="sk-..."

# Run the server in reload mode (auto-restart on code changes)
crewdbg serve --reload
```

### Project Dependencies

| Package | Purpose |
|---------|---------|
| `crewai` | Core agent framework (agents, tasks, crews) |
| `crewai-tools` | Tool base classes (`BaseTool`) |
| `fastapi` | API server |
| `uvicorn` | ASGI server for FastAPI |
| `httpx` | HTTP client (bridge communication) |
| `pydantic` | Data validation and serialization |
| `pdfplumber` | PDF text extraction |
| `pyyaml` | YAML config loading |

## Code Architecture

### Request Flow

```
User prompt (ImmDbg or HTTP)
    │
    ▼
FastAPI server (server.py)
    │
    ├── Selects crew based on crew_type
    ├── Creates BridgeClient
    ├── Loads PDF knowledge (if any)
    │
    ▼
Crew (crews/*.py)
    │
    ├── Creates agents via factory classes
    ├── Defines tasks with prompt interpolation
    ├── Runs sequential pipeline
    │
    ▼
Agent (via crewai)
    │
    ├── Receives task description
    ├── Queries knowledge base (if PDFs loaded)
    ├── Reasons about the task
    ├── Calls tools as needed
    │
    ▼
Tool (tools/*.py)
    │
    ├── Validates input via Pydantic schema
    ├── Calls BridgeClient.call(endpoint, params)
    │
    ▼
BridgeClient (tools/bridge_client.py)
    │
    ├── HTTP POST to ImmDbg bridge
    │
    ▼
Bridge Server (immdbg/crewdbg_lib/bridge_server.py)
    │
    ├── Routes to handler function
    ├── Acquires thread lock
    ├── Calls ImmLib API
    ├── Returns JSON response
    │
    ▼
Tool formats result as human-readable text
    │
    ▼
Agent uses result to reason and may call more tools
    │
    ▼
Final output returned to user
```

### Key Design Decisions

- **Synchronous tools**: All tools implement `_run()` (not `_arun()`). Debugger operations are inherently sequential, and the bridge is request-response.
- **Formatted output**: Tools return human-readable text (not raw JSON) so the LLM can reason about it directly.
- **Factory pattern for agents**: Each agent type has a factory class that handles tool selection and config loading. This keeps agent creation consistent and testable.
- **YAML configs**: Agent personas and task templates live in YAML files, making them easy to modify without touching Python code.
- **Bridge thread safety**: All ImmLib calls go through a `threading.Lock()` in the bridge server. ImmLib is not thread-safe.

## Adding a New Tool

**When to add a tool:** When you need to expose a new ImmLib operation or debugger capability to the agents.

### Step 1: Add the bridge handler (Python 2.7 side)

Edit `immdbg/crewdbg_lib/bridge_handlers.py`:

```python
def handle_thread_list(imm, params):
    """List all threads in the debugged process."""
    threads = []
    for thread_id in imm.getAllThreadIds():
        thread = imm.getThreadById(thread_id)
        threads.append({
            "id": thread_id,
            "entry": "0x%08X" % thread.getEntry(),
            "teb": "0x%08X" % thread.getTEB(),
        })
    return {"threads": threads, "count": len(threads)}


# Add to ROUTE_TABLE at bottom of file:
ROUTE_TABLE = {
    # ... existing ...
    "threads/list": handle_thread_list,
}
```

### Step 2: Create the tool class (Python 3 side)

Create `src/crewdbg/tools/thread_tools.py`:

```python
"""Thread management tools for Immunity Debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class ListThreadsTool(BaseTool):
    name: str = "immdbg_list_threads"
    description: str = "List all threads in the debugged process with their IDs and entry points."
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("threads/list", {})
        if "error" in result:
            return f"Error: {result['error']}"
        threads = result.get("threads", [])
        if not threads:
            return "No threads found."
        lines = [f"Threads ({result['count']}):"]
        for t in threads:
            lines.append(f"  ID: {t['id']}  Entry: {t['entry']}  TEB: {t['teb']}")
        return "\n".join(lines)
```

Key requirements:
- Extend `BaseTool`
- Define `name` (string, unique, prefix with `immdbg_`)
- Define `description` (string, clear enough for the LLM to know when to use it)
- Define `args_schema` (Pydantic BaseModel; use bare `BaseModel` for no-argument tools)
- Include `bridge_client: BridgeClient = Field(exclude=True)`
- Implement `_run()` returning a formatted string

### Step 3: Register the tool

Edit `src/crewdbg/tools/__init__.py`:

```python
from crewdbg.tools.thread_tools import ListThreadsTool

# Add to ALL_TOOLS_CLASSES list:
ALL_TOOLS_CLASSES = [
    # ... existing ...
    ListThreadsTool,
]
```

### Step 4: Assign to relevant agents

Edit the agent factory where this tool is needed (e.g., `agents/malware_analyst.py`):

```python
from crewdbg.tools.thread_tools import ListThreadsTool

# Add to the tools list in create():
tools = [
    # ... existing ...
    ListThreadsTool(bridge_client=bridge_client),
]
```

## Adding a New Agent

### Step 1: Define the persona in YAML

Edit `src/crewdbg/config/agents.yaml`:

```yaml
heap_specialist:
  role: >
    Heap Exploitation Specialist
  goal: >
    Analyze heap state and identify heap-based vulnerabilities including
    use-after-free, double-free, and heap overflow conditions.
  backstory: >
    You are an expert in Windows heap internals and heap exploitation
    techniques. You understand the Low Fragmentation Heap, segment heap,
    and legacy heap implementations.
```

### Step 2: Create the factory class

Create `src/crewdbg/agents/heap_specialist.py`:

```python
"""Heap Exploitation Specialist agent factory."""

from __future__ import annotations

from crewai import Agent

from crewdbg.agents.base import load_agents_config
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.tools.memory_tools import ReadMemoryTool, SearchMemoryTool
from crewdbg.tools.stack_heap_tools import AnalyzeHeapTool, AnalyzeStackTool
from crewdbg.tools.disassembly_tools import DisassembleTool
from crewdbg.tools.register_tools import GetRegistersTool
from crewdbg.tools.module_tools import ListModulesTool
from crewdbg.tools.eval_tools import EvalExpressionTool


class HeapSpecialistFactory:
    """Factory for creating Heap Exploitation Specialist agents."""

    @staticmethod
    def create(bridge_client: BridgeClient, knowledge_sources=None, llm=None) -> Agent:
        config = load_agents_config()["heap_specialist"]
        tools = [
            ReadMemoryTool(bridge_client=bridge_client),
            SearchMemoryTool(bridge_client=bridge_client),
            AnalyzeHeapTool(bridge_client=bridge_client),
            AnalyzeStackTool(bridge_client=bridge_client),
            DisassembleTool(bridge_client=bridge_client),
            GetRegistersTool(bridge_client=bridge_client),
            ListModulesTool(bridge_client=bridge_client),
            EvalExpressionTool(bridge_client=bridge_client),
        ]
        kwargs = {
            "role": config["role"].strip(),
            "goal": config["goal"].strip(),
            "backstory": config["backstory"].strip(),
            "tools": tools,
            "verbose": True,
        }
        if knowledge_sources:
            kwargs["knowledge_sources"] = knowledge_sources
        if llm:
            kwargs["llm"] = llm
        return Agent(**kwargs)
```

### Step 3: Register in `agents/__init__.py`

```python
from crewdbg.agents.heap_specialist import HeapSpecialistFactory
```

### Agent Design Guidelines

- **Curate tools carefully**: Don't give every agent every tool. Agents perform better with a focused toolkit relevant to their specialty.
- **Write clear backstories**: The backstory shapes how the LLM approaches problems. Be specific about the agent's expertise.
- **Use knowledge sources**: If the agent's domain has reference material (e.g., heap internals docs), attach it as PDF knowledge.

## Adding a New Crew Workflow

### Step 1: Define tasks in YAML

Edit `src/crewdbg/config/tasks.yaml`:

```yaml
heap_analysis_task:
  description: >
    Analyze the heap state of the debugged process.
    User's request: {prompt}
    Current debugger context: {context}
    Walk heap chunks, identify anomalies, and assess for exploitation.
  expected_output: >
    Heap analysis report including: heap chunk listing with sizes and flags,
    anomalies (corrupted headers, overlapping chunks, dangling pointers),
    and exploitation assessment.
  agent: heap_specialist
```

### Step 2: Create the crew class

Create `src/crewdbg/crews/heap_analysis_crew.py`:

```python
"""Heap Analysis crew."""

from __future__ import annotations

from crewai import Crew, Task, Process

from crewdbg.agents import BinaryAnalystFactory
from crewdbg.agents.heap_specialist import HeapSpecialistFactory
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.knowledge.manager import KnowledgeManager

import yaml
from pathlib import Path


def _load_tasks_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "tasks.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


class HeapAnalysisCrew:
    def __init__(self, bridge_client, pdf_paths=None, llm=None):
        knowledge_sources = None
        if pdf_paths:
            km = KnowledgeManager()
            knowledge_sources = km.get_pdf_sources(pdf_paths)

        self.binary_analyst = BinaryAnalystFactory.create(
            bridge_client, knowledge_sources=knowledge_sources, llm=llm
        )
        self.heap_specialist = HeapSpecialistFactory.create(
            bridge_client, knowledge_sources=knowledge_sources, llm=llm
        )

    def kickoff(self, prompt: str, context: str = "{}") -> str:
        tasks_config = _load_tasks_config()
        inputs = {"prompt": prompt, "context": context}

        recon_task = Task(
            description=tasks_config["recon_task"]["description"].format(**inputs),
            expected_output=tasks_config["recon_task"]["expected_output"],
            agent=self.binary_analyst,
        )

        heap_task = Task(
            description=tasks_config["heap_analysis_task"]["description"].format(**inputs),
            expected_output=tasks_config["heap_analysis_task"]["expected_output"],
            agent=self.heap_specialist,
            context=[recon_task],
        )

        crew = Crew(
            agents=[self.binary_analyst, self.heap_specialist],
            tasks=[recon_task, heap_task],
            process=Process.sequential,
            verbose=True,
        )

        return str(crew.kickoff())
```

### Step 3: Register in the server

Edit `src/crewdbg/server.py`:

```python
from crewdbg.crews.heap_analysis_crew import HeapAnalysisCrew

CREW_MAP = {
    # ... existing ...
    "heap": HeapAnalysisCrew,
}
```

### Step 4: Register in the PyCommand

Edit `immdbg/crewdbg.py`:

```python
CREW_TYPE_MAP = {
    # ... existing ...
    "heap": "heap",
}
```

Now `!crewdbg heap Analyze the heap for UAF conditions` works.

## Adding a New Knowledge Source Type

CrewDBG uses crewAI's knowledge system. To support a new document type beyond PDFs:

1. Create a custom knowledge source extending `BaseKnowledgeSource` from crewAI
2. Add a loader method to `src/crewdbg/knowledge/manager.py`
3. See [docs/knowledge.md](docs/knowledge.md) for the full knowledge architecture

## Modifying the Bridge

### Adding a new endpoint

See [immdbg/README.md](immdbg/README.md#adding-new-bridge-endpoints) for the step-by-step process.

### Changing bridge behavior

The bridge architecture:

```
bridge_server.py
  └── BridgeServer(BaseHTTPServer.HTTPServer)
        ├── BridgeRequestHandler.do_POST()
        │     ├── Parse JSON body
        │     ├── Look up handler in ROUTE_TABLE
        │     ├── Acquire thread lock
        │     ├── Call handler(imm, params)
        │     └── Return JSON response
        └── Thread management (start_background, stop)

bridge_handlers.py
  └── ROUTE_TABLE = { "endpoint": handler_function, ... }
        └── handler_function(imm, params) -> dict
```

**Important:** All handlers must be Python 2.7 compatible. No f-strings, no type hints, no `print()` function (use `print` statement or `imm.log()`).

### Testing bridge endpoints manually

With the bridge running, you can test endpoints directly:

```bash
# Check status
curl http://127.0.0.1:9100/status

# Read memory
curl -X POST http://127.0.0.1:9100/memory/read \
  -H "Content-Type: application/json" \
  -d '{"address": "0x00401000", "size": 64}'

# Disassemble
curl -X POST http://127.0.0.1:9100/disassemble \
  -H "Content-Type: application/json" \
  -d '{"address": "0x00401000", "count": 10}'
```

## Testing

### Running tests

```bash
cd crewdbg
pytest tests/ -v
```

### Writing tests

Tests should mock the `BridgeClient` to avoid needing a live Immunity Debugger instance:

```python
"""Example test for a tool."""

from unittest.mock import MagicMock

from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.tools.register_tools import GetRegistersTool


def test_get_registers():
    # Mock the bridge client
    mock_client = MagicMock(spec=BridgeClient)
    mock_client.call.return_value = {
        "registers": {
            "EAX": "0x00000001",
            "EBX": "0x00000000",
            "ECX": "0x7FFE0300",
            "EIP": "0x00401000",
            "ESP": "0x0019FA00",
        }
    }

    tool = GetRegistersTool(bridge_client=mock_client)
    result = tool._run()

    assert "EIP = 0x00401000" in result
    assert "ESP = 0x0019FA00" in result
    mock_client.call.assert_called_once_with("registers/get", {})


def test_get_registers_error():
    mock_client = MagicMock(spec=BridgeClient)
    mock_client.call.return_value = {"error": "Debugger not paused"}

    tool = GetRegistersTool(bridge_client=mock_client)
    result = tool._run()

    assert "Error:" in result
```

### Testing crews end-to-end

For integration testing, you can use the API server with a mock bridge:

```python
from fastapi.testclient import TestClient
from crewdbg.server import app

client = TestClient(app)

def test_status_endpoint():
    response = client.get("/status")
    assert response.status_code == 200
    assert "server" in response.json()
```

## Common Patterns

### Tool input validation

Always use Pydantic models for tool inputs:

```python
class MyToolInput(BaseModel):
    address: str = Field(..., description="Memory address in hex")  # Required
    size: int = Field(default=256, description="Bytes to read")     # Optional with default
```

### Error handling in tools

Tools should catch bridge errors and return readable messages:

```python
def _run(self, address: str) -> str:
    result = self.bridge_client.call("some/endpoint", {"address": address})
    if "error" in result:
        return f"Error: {result['error']}"
    # ... format result ...
```

### Output truncation

For tools that can return large outputs (e.g., searching all modules), truncate to avoid LLM context overflow:

```python
results = result.get("matches", [])
output_items = results[:100]  # Cap at 100
lines = [format_item(item) for item in output_items]
if len(results) > 100:
    lines.append(f"... showing 100 of {len(results)} results")
```

### Accessing YAML configs

Use the `load_agents_config()` helper from `agents/base.py` -- it caches the parsed YAML:

```python
from crewdbg.agents.base import load_agents_config

config = load_agents_config()
role = config["my_agent"]["role"].strip()
```
