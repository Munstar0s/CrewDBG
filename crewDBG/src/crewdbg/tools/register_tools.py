"""Register read/write tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class GetRegistersTool(BaseTool):
    name: str = "dbg_get_registers"
    description: str = "Get all current CPU register values from the debugged process."
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("registers/get", {})
        if "error" in result:
            return f"Error: {result['error']}"
        regs = result["registers"]
        lines = ["CPU Registers:"]
        # Group registers for readability
        gp_regs = ["EAX", "EBX", "ECX", "EDX", "ESI", "EDI", "EBP", "ESP", "EIP"]
        for reg in gp_regs:
            if reg in regs:
                lines.append(f"  {reg} = {regs[reg]}")
        # Any remaining registers
        for reg, val in sorted(regs.items()):
            if reg not in gp_regs:
                lines.append(f"  {reg} = {val}")
        return "\n".join(lines)


class SetRegisterInput(BaseModel):
    register: str = Field(..., description="Register name, e.g. 'EAX', 'EIP', 'ESP'")
    value: str = Field(..., description="Value to set in hex, e.g. '0x41414141'")


class SetRegisterTool(BaseTool):
    name: str = "dbg_set_register"
    description: str = "Set a CPU register to a specific value in the debugged process."
    args_schema: type[BaseModel] = SetRegisterInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, register: str, value: str) -> str:
        result = self.bridge_client.call(
            "registers/set", {"register": register, "value": value}
        )
        if "error" in result:
            return f"Error: {result['error']}"
        return f"Set {result['register']} = {result['value']}"
