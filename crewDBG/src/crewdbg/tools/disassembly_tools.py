"""Disassembly tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class DisassembleInput(BaseModel):
    address: str = Field(..., description="Start address for disassembly, e.g. '0x00401000'")
    count: int = Field(default=20, description="Number of instructions to disassemble (max 200)")


class DisassembleTool(BaseTool):
    name: str = "dbg_disassemble"
    description: str = (
        "Disassemble instructions starting at a given memory address. "
        "Returns formatted disassembly with addresses, opcodes, and mnemonics."
    )
    args_schema: type[BaseModel] = DisassembleInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str, count: int = 20) -> str:
        result = self.bridge_client.call(
            "disassemble", {"address": address, "count": min(count, 200)}
        )
        if "error" in result:
            return f"Error: {result['error']}"
        lines = result.get("disassembly", [])
        if not lines:
            return f"No instructions at {address}"
        return f"Disassembly at {address} ({len(lines)} instructions):\n" + "\n".join(lines)


class DisassembleFunctionInput(BaseModel):
    address: str = Field(..., description="Address within the function to disassemble")


class DisassembleFunctionTool(BaseTool):
    name: str = "dbg_disassemble_function"
    description: str = (
        "Disassemble an entire function containing the given address. "
        "Returns all basic blocks with formatted disassembly."
    )
    args_schema: type[BaseModel] = DisassembleFunctionInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str) -> str:
        result = self.bridge_client.call("disassemble/function", {"address": address})
        if "error" in result:
            return f"Error: {result['error']}"
        name = result.get("function_name", "unknown")
        lines = result.get("disassembly", [])
        if not lines:
            return f"No function found at {address}"
        return f"Function {name} ({len(lines)} instructions):\n" + "\n".join(lines)
