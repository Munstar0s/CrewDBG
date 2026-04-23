"""Memory read/write/search tools for the attached debugger."""

from __future__ import annotations

import json
from typing import Any

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class ReadMemoryInput(BaseModel):
    address: str = Field(..., description="Memory address in hex, e.g. '0x7FFE0300'")
    size: int = Field(default=256, description="Number of bytes to read (max 4096)")


class ReadMemoryTool(BaseTool):
    name: str = "dbg_read_memory"
    description: str = (
        "Read raw bytes from a memory address in the debugged process. "
        "Returns hex dump and ASCII representation."
    )
    args_schema: type[BaseModel] = ReadMemoryInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str, size: int = 256) -> str:
        result = self.bridge_client.call("memory/read", {"address": address, "size": min(size, 4096)})
        if "error" in result:
            return f"Error: {result['error']}"
        lines = []
        hex_data = result["hex"]
        ascii_data = result["ascii"]
        base = int(address, 16)
        for i in range(0, len(hex_data), 32):
            offset = i // 2
            hex_chunk = " ".join(hex_data[i + j:i + j + 2] for j in range(0, min(32, len(hex_data) - i), 2))
            ascii_chunk = ascii_data[offset:offset + 16]
            lines.append(f"0x{base + offset:08X}  {hex_chunk:<48s}  {ascii_chunk}")
        return "\n".join(lines)


class WriteMemoryInput(BaseModel):
    address: str = Field(..., description="Memory address in hex, e.g. '0x7FFE0300'")
    data: str = Field(..., description="Hex-encoded bytes to write, e.g. '90909090'")


class WriteMemoryTool(BaseTool):
    name: str = "dbg_write_memory"
    description: str = "Write bytes to a memory address in the debugged process."
    args_schema: type[BaseModel] = WriteMemoryInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, address: str, data: str) -> str:
        result = self.bridge_client.call("memory/write", {"address": address, "data": data})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Wrote {result['bytes_written']} bytes to {address}"


class SearchMemoryInput(BaseModel):
    pattern: str = Field(..., description="Hex byte pattern to search for, e.g. 'FF154142'")


class SearchMemoryTool(BaseTool):
    name: str = "dbg_search_memory"
    description: str = (
        "Search the debugged process memory for a byte pattern. "
        "Returns addresses where the pattern was found."
    )
    args_schema: type[BaseModel] = SearchMemoryInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, pattern: str) -> str:
        result = self.bridge_client.call("memory/search", {"pattern": pattern})
        if "error" in result:
            return f"Error: {result['error']}"
        matches = result["matches"]
        if not matches:
            return f"Pattern '{pattern}' not found in memory."
        output = f"Found {result['count']} matches:\n"
        output += "\n".join(f"  {addr}" for addr in matches[:50])
        if result["count"] > 50:
            output += f"\n  ... and {result['count'] - 50} more"
        return output
