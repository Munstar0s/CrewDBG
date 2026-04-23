"""Instruction and string search tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class SearchInstructionsInput(BaseModel):
    pattern: str = Field(
        ...,
        description=(
            "Instruction pattern to search for, e.g. 'RET', 'POP EAX # RET', "
            "'JMP ESP', 'POP POP RET'. Uses debugger search syntax."
        ),
    )
    module: str = Field(
        default="",
        description=(
            "Module name to search in (e.g. 'essfunc.dll'). "
            "Leave empty to search all non-ASLR modules."
        ),
    )


class SearchInstructionsTool(BaseTool):
    name: str = "dbg_search_instructions"
    description: str = (
        "Search for instruction sequences (ROP gadgets) across loaded modules. "
        "By default searches non-ASLR modules only. Essential for ROP chain construction "
        "and finding JMP ESP / POP POP RET gadgets."
    )
    args_schema: type[BaseModel] = SearchInstructionsInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, pattern: str, module: str = "") -> str:
        params = {"pattern": pattern}
        if module:
            params["module"] = module
        result = self.bridge_client.call("search/instructions", params)
        if "error" in result:
            return f"Error: {result['error']}"
        results = result.get("results", [])
        if not results:
            scope = f"in {module}" if module else "in non-ASLR modules"
            return f"No matches for '{pattern}' {scope}."
        lines = [f"Found {result['count']} matches for '{pattern}':"]
        for r in results[:100]:
            mod_name = r.get("module", "")
            prefix = f"[{mod_name}] " if mod_name else ""
            lines.append(f"  {prefix}{r['address']}  {r['instruction']}")
        if result.get("truncated") or result["count"] > 100:
            lines.append(f"  ... showing 100 of {result['count']} results")
        return "\n".join(lines)


class SearchStringsInput(BaseModel):
    query: str = Field(..., description="String to search for in memory")
    module: str = Field(
        default="",
        description="Module name to search in. Leave empty to search all memory.",
    )


class SearchStringsTool(BaseTool):
    name: str = "dbg_search_strings"
    description: str = (
        "Search for ASCII strings in the debugged process memory or specific modules."
    )
    args_schema: type[BaseModel] = SearchStringsInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, query: str, module: str = "") -> str:
        params = {"query": query}
        if module:
            params["module"] = module
        result = self.bridge_client.call("search/strings", params)
        if "error" in result:
            return f"Error: {result['error']}"
        results = result.get("results", [])
        if not results:
            return f"String '{query}' not found."
        lines = [f"Found {result['count']} occurrences of '{query}':"]
        for r in results:
            lines.append(f"  {r['address']}")
        return "\n".join(lines)
