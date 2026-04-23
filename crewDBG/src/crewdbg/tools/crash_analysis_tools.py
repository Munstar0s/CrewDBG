"""WinDbg-specific crash analysis and advanced tools."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class CrashAnalysisTool(BaseTool):
    name: str = "dbg_analyze_crash"
    description: str = (
        "Run automated crash analysis (WinDbg !analyze -v). Returns detailed crash "
        "triage including exception type, faulting instruction, call stack, and "
        "exploitability assessment. This is WinDbg's most powerful built-in feature."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("analyze/crash", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return result.get("output", "No crash analysis output.")


class ListThreadsTool(BaseTool):
    name: str = "dbg_list_threads"
    description: str = (
        "List all threads in the debugged process with their IDs, status, "
        "and current instruction pointers."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("threads/list", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return result.get("output", "No thread information.")


class SwitchThreadInput(BaseModel):
    thread_id: int = Field(..., description="Thread ID to switch to (e.g., 0, 1, 2)")


class SwitchThreadTool(BaseTool):
    name: str = "dbg_switch_thread"
    description: str = "Switch the debugger context to a specific thread by ID."
    args_schema: type[BaseModel] = SwitchThreadInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, thread_id: int) -> str:
        result = self.bridge_client.call("threads/switch", {"thread_id": thread_id})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Switched to thread {thread_id}.\n{result.get('output', '')}"


class ResolveSymbolInput(BaseModel):
    address: str = Field(..., description="Address to resolve, e.g. '0x00401000'")


class ResolveSymbolTool(BaseTool):
    name: str = "dbg_resolve_symbol"
    description: str = (
        "Resolve a memory address to its nearest symbol name. "
        "Returns the module and function name if available."
    )
    args_schema: type[BaseModel] = ResolveSymbolInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str) -> str:
        result = self.bridge_client.call("symbols/resolve", {"address": address})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"{address} = {result.get('symbol', 'unknown')}"


class DumpTypeInput(BaseModel):
    type_name: str = Field(..., description="Type name, e.g. '_EPROCESS', 'ntdll!_TEB'")
    address: str = Field(..., description="Address of the structure instance")


class DumpTypeTool(BaseTool):
    name: str = "dbg_dump_type"
    description: str = (
        "Dump a typed structure at a memory address. Shows field names, "
        "offsets, and values. Useful for analyzing Windows internal structures."
    )
    args_schema: type[BaseModel] = DumpTypeInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, type_name: str, address: str) -> str:
        result = self.bridge_client.call("types/dump", {"type_name": type_name, "address": address})
        if "error" in result:
            return f"Error: {result['error']}"
        return result.get("output", "No type dump output.")
