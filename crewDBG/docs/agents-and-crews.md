# CrewDBG Agents and Crews Guide

This document covers the specialist agents and multi-agent crew workflows in CrewDBG.

## Table of Contents

- [Agent Overview](#agent-overview)
- [Agent Details](#agent-details)
  - [Binary Analyst](#binary-analyst)
  - [Exploit Analyst](#exploit-analyst)
  - [Vulnerability Researcher](#vulnerability-researcher)
  - [Malware Analyst](#malware-analyst)
  - [ROP Specialist](#rop-specialist)
- [Crew Workflows](#crew-workflows)
  - [General Analysis](#general-analysis)
  - [Exploit Development](#exploit-development)
  - [Vulnerability Analysis](#vulnerability-analysis)
  - [Malware Analysis](#malware-analysis)
- [Customization](#customization)
  - [Modifying Agent Personas](#modifying-agent-personas)
  - [Changing Agent Tools](#changing-agent-tools)
  - [Modifying Task Templates](#modifying-task-templates)
  - [Creating Custom Crews](#creating-custom-crews)
- [How Agents Make Decisions](#how-agents-make-decisions)

## Agent Overview

CrewDBG includes 5 specialist agents, each with a curated set of tools and a domain-specific persona:

| Agent | Specialty | Tools | Use Case |
|-------|-----------|-------|----------|
| **Binary Analyst** | Reverse engineering, code mapping | 10 tools | Recon, structure analysis |
| **Exploit Analyst** | Exploit construction | 12 tools | Building exploits |
| **Vuln Researcher** | Bug finding and classification | 11 tools | Vulnerability assessment |
| **Malware Analyst** | Dynamic behavior analysis | 15 tools | Malware tracing |
| **ROP Specialist** | Return-oriented programming | 8 tools | ROP chain construction |

Each agent is defined by:
1. **Persona** (YAML): Role, goal, and backstory in `config/agents.yaml`
2. **Factory class** (Python): Tool selection and construction in `agents/<name>.py`

## Agent Details

### Binary Analyst

**File:** `src/crewdbg/agents/binary_analyst.py`
**Config key:** `binary_analyst`

**Role:** Binary Structure Analyst

**When used:** Reconnaissance phase of all workflows. Maps binary structure, identifies functions, and provides context for other agents.

**Tools:**
- ReadMemoryTool
- DisassembleTool
- DisassembleFunctionTool
- GetRegistersTool
- ListModulesTool
- GetModuleInfoTool
- SearchInstructionsTool
- SearchStringsTool
- AnalyzeStackTool
- EvalExpressionTool

**Typical actions:**
- List loaded modules and their protection status
- Disassemble the function at EIP
- Identify strings and cross-references
- Map the call graph around a crash point

---

### Exploit Analyst

**File:** `src/crewdbg/agents/exploit_analyst.py`
**Config key:** `exploit_analyst`

**Role:** Exploit Development Analyst

**When used:** Building exploits after a vulnerability has been identified.

**Tools:**
- ReadMemoryTool
- SearchMemoryTool
- DisassembleTool
- DisassembleFunctionTool
- GetRegistersTool
- AnalyzeStackTool
- GetSEHChainTool
- ListModulesTool
- GetModuleInfoTool
- SearchInstructionsTool
- SetBreakpointTool
- EvalExpressionTool

**Typical actions:**
- Analyze crash state and register control
- Calculate buffer overflow offsets
- Find JMP ESP or POP POP RET gadgets
- Walk SEH chain for overwrite targets
- Identify bad characters
- Outline payload structure

---

### Vulnerability Researcher

**File:** `src/crewdbg/agents/vuln_researcher.py`
**Config key:** `vuln_researcher`

**Role:** Vulnerability Researcher

**When used:** Classifying and root-causing vulnerabilities.

**Tools:**
- ReadMemoryTool
- SearchMemoryTool
- DisassembleTool
- DisassembleFunctionTool
- GetRegistersTool
- AnalyzeStackTool
- AnalyzeHeapTool
- GetSEHChainTool
- ListModulesTool
- SetBreakpointTool
- EvalExpressionTool

**Typical actions:**
- Classify vulnerability type (overflow, UAF, format string, etc.)
- Determine root cause and controllable inputs
- Assess exploitability (CVSS-like rating)
- Check memory protections that affect exploitation

---

### Malware Analyst

**File:** `src/crewdbg/agents/malware_analyst.py`
**Config key:** `malware_analyst`

**Role:** Malware Behavior Analyst

**When used:** Dynamic analysis of suspicious binaries.

**Tools:**
- ReadMemoryTool
- SearchMemoryTool
- DisassembleTool
- GetRegistersTool
- SetBreakpointTool
- ListBreakpointsTool
- RemoveBreakpointTool
- ListModulesTool
- GetModuleInfoTool
- StepIntoTool
- StepOverTool
- RunTool
- PauseTool
- SearchStringsTool
- EvalExpressionTool

**Typical actions:**
- Set breakpoints on suspicious API calls (CreateFile, WriteFile, connect, etc.)
- Trace execution through unpacking routines
- Identify C2 communication patterns
- Monitor for persistence mechanisms
- Track injected code

This agent has the most tools (15), including all execution control tools, because dynamic analysis requires fine-grained control over program execution.

---

### ROP Specialist

**File:** `src/crewdbg/agents/rop_specialist.py`
**Config key:** `rop_specialist`

**Role:** ROP Chain Construction Specialist

**When used:** When DEP bypass is needed and a ROP chain must be constructed.

**Tools:**
- ReadMemoryTool
- DisassembleTool
- GetRegistersTool
- ListModulesTool
- GetModuleInfoTool
- SearchInstructionsTool
- AnalyzeStackTool
- EvalExpressionTool

**Typical actions:**
- Identify non-ASLR modules for stable gadget addresses
- Search for specific gadget patterns (POP/POP/RET, PUSHAD/RET, etc.)
- Verify gadget side effects by disassembling surrounding instructions
- Build VirtualProtect or VirtualAlloc ROP chains
- Account for bad characters in gadget addresses

---

## Crew Workflows

Crews are multi-agent pipelines where each agent's output feeds into the next agent's context.

### General Analysis

**File:** `src/crewdbg/crews/general_analysis_crew.py`
**Crew type:** `general`
**Command:** `!crewdbg analyze <prompt>`

**Pipeline:**

```
Binary Analyst (all 22 tools)
    └── Single task driven entirely by user prompt
```

**When to use:** Ad-hoc questions, quick checks, anything that doesn't fit a specific workflow. The agent gets all tools and uses whatever is needed.

**Example prompts:**
- `"What function is at EIP? Disassemble it and explain what it does."`
- `"List all non-ASLR modules and their sizes"`
- `"Read 128 bytes at ESP and tell me if I see a NOP sled"`

---

### Exploit Development

**File:** `src/crewdbg/crews/exploit_dev_crew.py`
**Crew type:** `exploit`
**Command:** `!crewdbg exploit <prompt>`

**Pipeline:**

```
1. Binary Analyst       → Recon: map binary, modules, crash context
       │
       ▼
2. Vuln Researcher      → Classify vulnerability, assess exploitability
       │
       ▼
3. Exploit Analyst      → Build exploit strategy, find addresses, calc offsets
       │
       ▼
4. ROP Specialist       → Construct ROP chain (if DEP bypass needed)
```

Each agent receives the output of all previous agents as context.

**When to use:** After a crash or vulnerability has been found and you want help building an exploit.

**Example prompts:**
- `"EIP is 0x41414141 after sending 3000 'A's. Build a working exploit."`
- `"The SEH handler is overwritten. Build an SEH-based exploit bypassing SafeSEH."`
- `"Develop a DEP bypass using ROP for the vulnserver TRUN command."`

---

### Vulnerability Analysis

**File:** `src/crewdbg/crews/vuln_analysis_crew.py`
**Crew type:** `vuln`
**Command:** `!crewdbg vuln <prompt>`

**Pipeline:**

```
1. Binary Analyst       → Recon: map crash context and binary structure
       │
       ▼
2. Vuln Researcher      → Classify, root-cause, assess exploitability
```

**When to use:** When you have a crash or suspicious behavior and want to understand what the vulnerability is before attempting exploitation.

**Example prompts:**
- `"The program crashed at this point. What type of vulnerability is this?"`
- `"Characterize the heap corruption I'm seeing and rate exploitability."`
- `"Is this crash in a reachable code path? What input triggers it?"`

---

### Malware Analysis

**File:** `src/crewdbg/crews/malware_analysis_crew.py`
**Crew type:** `malware`
**Command:** `!crewdbg malware <prompt>`

**Pipeline:**

```
1. Binary Analyst       → Recon: map imports, sections, packer indicators
       │
       ▼
2. Malware Analyst      → Dynamic analysis: trace behavior, API calls, C2
```

**When to use:** Analyzing a suspicious or known-malicious binary.

**Example prompts:**
- `"Trace the execution and identify what APIs this sample calls."`
- `"Look for network communication and identify C2 endpoints."`
- `"Is this sample packed? Find the unpacking routine and the OEP."`

---

## Customization

### Modifying Agent Personas

Edit `src/crewdbg/config/agents.yaml`. Each agent has three fields:

```yaml
agent_name:
  role: >
    Short role title (shown in logs)
  goal: >
    What the agent is trying to achieve. Be specific.
    The goal directly shapes the agent's behavior.
  backstory: >
    The agent's expertise and approach. This is the most
    impactful field -- it determines how the LLM reasons
    about problems.
```

**Tips:**
- Be specific in the backstory about what techniques the agent knows
- Mention specific knowledge domains (e.g., "Windows heap internals", "x86 calling conventions")
- The goal should describe the desired outcome, not the process

### Changing Agent Tools

Edit the factory class in `src/crewdbg/agents/<agent>.py`. The `tools` list in the `create()` method determines what the agent can do:

```python
tools = [
    ReadMemoryTool(bridge_client=bridge_client),
    # Add or remove tools here
]
```

**Guidelines:**
- Give agents only the tools they need -- fewer tools = better tool selection by the LLM
- Execution tools (StepInto, Run, etc.) should only go to agents that need fine-grained control
- Write tools (WriteMemory, SetRegister) should be used carefully -- only give them to agents that need to modify state

### Modifying Task Templates

Edit `src/crewdbg/config/tasks.yaml`. Tasks use `{prompt}` and `{context}` interpolation:

```yaml
my_task:
  description: >
    Do something specific. The user asked: {prompt}
    Debugger state: {context}
  expected_output: >
    Describe what a good result looks like.
    Be specific about format and content.
  agent: agent_name
```

**Tips:**
- `expected_output` shapes what the agent produces -- be explicit about the format you want
- Include `{context}` when the task needs debugger state (registers, EIP)
- Tasks later in a pipeline automatically receive earlier tasks' output as context

### Creating Custom Crews

See [DEVELOPMENT.md](../DEVELOPMENT.md#adding-a-new-crew-workflow) for step-by-step instructions.

The key design decisions when creating a crew:
1. **Which agents** participate and in what order
2. **Task dependencies** -- which tasks feed context to later tasks
3. **Process type** -- `sequential` (ordered pipeline) or `hierarchical` (manager delegates)

---

## How Agents Make Decisions

Understanding how agents use tools helps you write better prompts and configure better agents.

### The Agent Loop

```
1. Agent receives task description + context from previous tasks
2. Agent queries knowledge base (if PDFs loaded) for relevant info
3. Agent reasons about what to do first
4. Agent selects a tool and provides arguments
5. Tool executes and returns formatted text
6. Agent reads the result and reasons about next steps
7. Repeat steps 4-6 until the agent has enough information
8. Agent produces final output matching expected_output
```

### What Makes Agents Choose Tools

The LLM selects tools based on:
- **Tool name**: Should be descriptive (e.g., `immdbg_search_instructions`)
- **Tool description**: The most important factor. Write clear descriptions that explain *when* and *why* to use the tool.
- **Current context**: What the agent knows so far from previous tool calls and task context
- **Goal and backstory**: Shape the agent's overall reasoning approach

### Improving Agent Behavior

If an agent makes poor tool choices:
1. **Improve the tool description** -- make it clearer when the tool should be used
2. **Improve the backstory** -- add specific knowledge about the agent's workflow
3. **Improve the task description** -- be more specific about what steps to take
4. **Reduce available tools** -- fewer choices = better selection
