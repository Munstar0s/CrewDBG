"""Expression evaluation tool for the attached debugger."""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from crewdbg.tools.bridge_client import BridgeClient


class EvalExpressionInput(BaseModel):
    expression: str = Field(
        ...,
        description=(
            "Debugger expression to evaluate, e.g. '[ESP+4]', 'kernel32.CreateFileA', "
            "'EAX+0x10'. Supports register names, module.function, and arithmetic."
        ),
    )


class EvalExpressionTool(BaseTool):
    name: str = "dbg_eval_expression"
    description: str = (
        "Evaluate a debugger expression and return its value. "
        "Supports register references, module.function addresses, "
        "memory dereferences, and arithmetic."
    )
    args_schema: type[BaseModel] = EvalExpressionInput
    bridge_client: BridgeClient = Field(exclude=True)

    def _run(self, expression: str) -> str:
        result = self.bridge_client.call("eval", {"expression": expression})
        if "error" in result:
            return f"Error: {result['error']}"
        return f"{expression} = {result['value']}"
