"""crewAI tools for the attached debugger integration."""

from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.tools.memory_tools import ReadMemoryTool, WriteMemoryTool, SearchMemoryTool
from crewdbg.tools.breakpoint_tools import (
    SetBreakpointTool,
    ListBreakpointsTool,
    RemoveBreakpointTool,
)
from crewdbg.tools.disassembly_tools import DisassembleTool, DisassembleFunctionTool
from crewdbg.tools.register_tools import GetRegistersTool, SetRegisterTool
from crewdbg.tools.stack_heap_tools import (
    AnalyzeStackTool,
    AnalyzeHeapTool,
    GetSEHChainTool,
)
from crewdbg.tools.module_tools import ListModulesTool, GetModuleInfoTool
from crewdbg.tools.search_tools import SearchInstructionsTool, SearchStringsTool
from crewdbg.tools.execution_tools import StepIntoTool, StepOverTool, RunTool, PauseTool
from crewdbg.tools.eval_tools import EvalExpressionTool
from crewdbg.tools.crash_analysis_tools import (
    CrashAnalysisTool,
    ListThreadsTool,
    SwitchThreadTool,
    ResolveSymbolTool,
    DumpTypeTool,
)

ALL_TOOLS_CLASSES = [
    ReadMemoryTool,
    WriteMemoryTool,
    SearchMemoryTool,
    SetBreakpointTool,
    ListBreakpointsTool,
    RemoveBreakpointTool,
    DisassembleTool,
    DisassembleFunctionTool,
    GetRegistersTool,
    SetRegisterTool,
    AnalyzeStackTool,
    AnalyzeHeapTool,
    GetSEHChainTool,
    ListModulesTool,
    GetModuleInfoTool,
    SearchInstructionsTool,
    SearchStringsTool,
    StepIntoTool,
    StepOverTool,
    RunTool,
    PauseTool,
    EvalExpressionTool,
    # WinDbg-specific tools (no-op on ImmDbg bridge, active on WinDbg bridge)
    CrashAnalysisTool,
    ListThreadsTool,
    SwitchThreadTool,
    ResolveSymbolTool,
    DumpTypeTool,
]


def create_all_tools(bridge_client: BridgeClient) -> list:
    """Instantiate all tools with the given bridge client."""
    return [cls(bridge_client=bridge_client) for cls in ALL_TOOLS_CLASSES]
