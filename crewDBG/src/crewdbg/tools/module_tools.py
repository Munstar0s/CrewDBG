"""Module enumeration and info tools for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class ListModulesTool(BaseTool):
    name: str = "dbg_list_modules"
    description: str = (
        "List all loaded modules in the debugged process with their base addresses "
        "and protection status (ASLR, DEP, SafeSEH, Rebase)."
    )
    args_schema: type[BaseModel] = BaseModel
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self) -> str:
        result = self.bridge_client.call("modules/list", {})
        if "error" in result:
            return f"Error: {result['error']}"
        modules = result.get("modules", [])
        if not modules:
            return "No modules loaded."
        lines = [f"Loaded modules ({result['count']}):"]
        lines.append(
            f"  {'Name':<25} {'Base':<14} {'Size':<10} {'ASLR':<6} {'DEP':<6} {'SafeSEH':<8} {'Rebase'}"
        )
        lines.append("  " + "-" * 80)
        for mod in modules:
            lines.append(
                f"  {mod['name']:<25} {mod['base']:<14} {mod['size']:<10} "
                f"{str(mod['aslr']):<6} {str(mod['dep']):<6} "
                f"{str(mod['safeseh']):<8} {str(mod['rebase'])}"
            )
        return "\n".join(lines)


class GetModuleInfoInput(BaseModel):
    module_name: str = Field(..., description="Name of the module, e.g. 'kernel32.dll'")


class GetModuleInfoTool(BaseTool):
    name: str = "dbg_get_module_info"
    description: str = (
        "Get detailed information about a loaded module including "
        "sections, protections, and entry point."
    )
    args_schema: type[BaseModel] = GetModuleInfoInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, module_name: str) -> str:
        result = self.bridge_client.call("modules/info", {"module_name": module_name})
        if "error" in result:
            return f"Error: {result['error']}"
        lines = [
            f"Module: {result['name']}",
            f"  Path: {result.get('path', 'N/A')}",
            f"  Base: {result['base']}",
            f"  Size: {result['size']}",
            f"  Entry: {result['entry']}",
            f"  ASLR: {result['aslr']}",
            f"  DEP: {result['dep']}",
            f"  SafeSEH: {result['safeseh']}",
            "",
            "  Sections:",
        ]
        for section in result.get("sections", []):
            lines.append(f"    {section['name']:<10} {section['address']:<14} Size: {section['size']}")
        return "\n".join(lines)
