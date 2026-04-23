"""Stack, heap, and SEH analysis tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class AnalyzeStackInput(BaseModel):
    depth: int = Field(default=64, description="Number of DWORD entries to read from the stack (max 256)")


class AnalyzeStackTool(BaseTool):
    name: str = "dbg_analyze_stack"
    description: str = (
        "Analyze the current thread stack. Shows stack entries with addresses, "
        "values, and module annotations where applicable."
    )
    args_schema: type[BaseModel] = AnalyzeStackInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, depth: int = 64) -> str:
        result = self.bridge_client.call("stack/analyze", {"depth": min(depth, 256)})
        if "error" in result:
            return f"Error: {result['error']}"
        lines = [f"Stack at ESP={result['esp']} ({result['depth']} entries):"]
        lines.append(f"{'Offset':<10} {'Address':<14} {'Value':<14} {'Module'}")
        lines.append("-" * 55)
        for entry in result["entries"]:
            module = entry.get("module", "")
            lines.append(
                f"{entry['offset']:<10} {entry['address']:<14} {entry['value']:<14} {module}"
            )
        return "\n".join(lines)


class AnalyzeHeapTool(BaseTool):
    name: str = "dbg_analyze_heap"
    description: str = (
        "Analyze the heap state of the debugged process. "
        "Shows heap chunks with addresses, sizes, and flags."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("heap/analyze", {})
        if "error" in result:
            return f"Error: {result['error']}"
        heaps = result.get("heaps", [])
        if not heaps:
            return "No heap information available."
        lines = [f"Heap analysis ({result['heap_count']} heaps):"]
        for heap in heaps:
            lines.append(f"\nHeap at {heap['heap_address']} ({heap['chunk_count']} chunks):")
            lines.append(f"  {'Address':<14} {'Size':<10} {'Flags'}")
            for chunk in heap["chunks"][:50]:
                lines.append(f"  {chunk['address']:<14} {chunk['size']:<10} {chunk['flags']}")
            if heap["chunk_count"] > 50:
                lines.append(f"  ... and {heap['chunk_count'] - 50} more chunks")
        return "\n".join(lines)


class GetSEHChainTool(BaseTool):
    name: str = "dbg_get_seh_chain"
    description: str = (
        "Walk the Structured Exception Handler (SEH) chain. "
        "Shows handler addresses, modules, and SafeSEH status. "
        "Critical for SEH-based exploit development."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("seh/chain", {})
        if "error" in result:
            return f"Error: {result['error']}"
        chain = result.get("seh_chain", [])
        if not chain:
            return "No SEH chain found (or not in exception state)."
        lines = [f"SEH Chain ({result['length']} entries):"]
        lines.append(f"  {'#':<4} {'Handler':<14} {'Next':<14} {'Module':<20} {'SafeSEH'}")
        lines.append("  " + "-" * 60)
        for i, entry in enumerate(chain):
            module = entry.get("module", "N/A")
            safeseh = str(entry.get("safeseh", "N/A"))
            lines.append(
                f"  {i:<4} {entry['handler']:<14} {entry['next']:<14} {module:<20} {safeseh}"
            )
        return "\n".join(lines)
