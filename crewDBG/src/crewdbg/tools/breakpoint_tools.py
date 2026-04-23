"""Breakpoint management tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class SetBreakpointInput(BaseModel):
    address: str = Field(..., description="Address to set breakpoint at, e.g. '0x00401000'")
    bp_type: str = Field(default="soft", description="Breakpoint type: 'soft', 'hard', or 'memory'")


class SetBreakpointTool(BaseTool):
    name: str = "dbg_set_breakpoint"
    description: str = "Set a breakpoint at a memory address in the debugged process."
    args_schema: type[BaseModel] = SetBreakpointInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str, bp_type: str = "soft") -> str:
        result = self.bridge_client.call("breakpoints/set", {"address": address, "bp_type": bp_type})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Breakpoint ({bp_type}) set at {address}"


class ListBreakpointsTool(BaseTool):
    name: str = "dbg_list_breakpoints"
    description: str = "List all active breakpoints in the debugger."
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("breakpoints/list", {})
        bps = result.get("breakpoints", [])
        if not bps:
            return "No active breakpoints."
        lines = [f"Active breakpoints ({result['count']}):"]
        for bp in bps:
            lines.append(f"  {bp['address']}")
        return "\n".join(lines)


class RemoveBreakpointInput(BaseModel):
    address: str = Field(..., description="Address of the breakpoint to remove")


class RemoveBreakpointTool(BaseTool):
    name: str = "dbg_remove_breakpoint"
    description: str = "Remove a breakpoint from a memory address."
    args_schema: type[BaseModel] = RemoveBreakpointInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str) -> str:
        result = self.bridge_client.call("breakpoints/remove", {"address": address})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Breakpoint removed at {address}"
