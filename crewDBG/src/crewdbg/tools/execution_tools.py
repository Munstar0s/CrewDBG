"""Execution control tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class StepIntoTool(BaseTool):
    name: str = "dbg_step_into"
    description: str = (
        "Execute a single instruction, stepping into function calls. "
        "Returns the new EIP after stepping."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("execution/step_into", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Stepped into. EIP = {result['eip']}"


class StepOverTool(BaseTool):
    name: str = "dbg_step_over"
    description: str = (
        "Execute a single instruction, stepping over function calls. "
        "Returns the new EIP after stepping."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("execution/step_over", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Stepped over. EIP = {result['eip']}"


class RunTool(BaseTool):
    name: str = "dbg_run"
    description: str = "Continue execution of the debugged process until a breakpoint or exception."
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("execution/run", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return "Execution resumed."


class PauseTool(BaseTool):
    name: str = "dbg_pause"
    description: str = "Pause the debugged process execution."
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("execution/pause", {})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Execution paused at EIP = {result['eip']}"
