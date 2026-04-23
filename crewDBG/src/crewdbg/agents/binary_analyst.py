"""Binary Structure Analyst agent factory."""

from __future__ import annotations

from crewai import Agent

from crewdbg.agents.base import load_agents_config
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.tools.memory_tools import ReadMemoryTool
from crewdbg.tools.disassembly_tools import DisassembleTool, DisassembleFunctionTool
from crewdbg.tools.register_tools import GetRegistersTool
from crewdbg.tools.module_tools import ListModulesTool, GetModuleInfoTool
from crewdbg.tools.search_tools import SearchInstructionsTool, SearchStringsTool
from crewdbg.tools.stack_heap_tools import AnalyzeStackTool
from crewdbg.tools.eval_tools import EvalExpressionTool


class BinaryAnalystFactory:
    """Factory for creating Binary Structure Analyst agents."""

    @staticmethod
    def create(bridge_client: BridgeClient, knowledge_sources=None, llm=None) -> Agent:
        config = load_agents_config()["binary_analyst"]
        tools = [
            ReadMemoryTool(bridge_client=bridge_client),
            DisassembleTool(bridge_client=bridge_client),
            DisassembleFunctionTool(bridge_client=bridge_client),
            GetRegistersTool(bridge_client=bridge_client),
            ListModulesTool(bridge_client=bridge_client),
            GetModuleInfoTool(bridge_client=bridge_client),
            SearchInstructionsTool(bridge_client=bridge_client),
            SearchStringsTool(bridge_client=bridge_client),
            AnalyzeStackTool(bridge_client=bridge_client),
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
