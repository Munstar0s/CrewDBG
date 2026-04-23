"""Abstraction layer over PyKD for testability and API consistency.

This wrapper provides a clean interface that bridge handlers call,
isolating PyKD-specific details and handling 32/64-bit differences.
"""

from __future__ import annotations

from typing import Any

import pykd


class WinDbgWrapper:
    """Abstraction over pykd that provides debugger operations."""

    def __init__(self):
        self._breakpoints: dict[int, int] = {}  # address -> bp_id

    @property
    def is_64bit(self) -> bool:
        return pykd.is64bitSystem()

    @property
    def pointer_size(self) -> int:
        return 8 if self.is_64bit else 4

    @property
    def ip_register(self) -> str:
        return "rip" if self.is_64bit else "eip"

    @property
    def sp_register(self) -> str:
        return "rsp" if self.is_64bit else "esp"

    @property
    def bp_register(self) -> str:
        return "rbp" if self.is_64bit else "ebp"

    def _register_names(self) -> list[str]:
        """Return the register names for the current architecture."""
        if self.is_64bit:
            return [
                "rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp", "rip",
                "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15",
            ]
        return ["eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp", "eip"]

    def read_memory(self, address: int, size: int) -> bytes:
        """Read raw bytes from a memory address."""
        data = pykd.loadBytes(address, size)
        return bytes(data)

    def write_memory(self, address: int, data: bytes) -> int:
        """Write bytes to a memory address. Returns bytes written."""
        pykd.writeBytes(address, list(data))
        return len(data)

    def search_memory(self, pattern: bytes, start: int = 0, length: int = 0) -> list[int]:
        """Search memory for a byte pattern."""
        if start == 0 and length == 0:
            # Search all user-mode memory
            output = pykd.dbgCommand(f's -b 0 L?0x7FFFFFFF {" ".join(f"{b:02x}" for b in pattern)}')
            results = []
            for line in output.strip().splitlines():
                parts = line.strip().split()
                if parts:
                    try:
                        results.append(int(parts[0], 16))
                    except ValueError:
                        continue
            return results
        return list(pykd.searchMemory(start, length, pattern))

    def disassemble(self, address: int) -> tuple[str, int, str]:
        """Disassemble one instruction. Returns (instruction, size, opcode_hex)."""
        d = pykd.disasm(address)
        instruction = d.instruction()
        length = d.length()
        opcode_bytes = self.read_memory(address, length)
        opcode_hex = opcode_bytes.hex().upper()
        return instruction, length, opcode_hex

    def disassemble_function(self, address: int) -> list[tuple[int, str, str]]:
        """Disassemble a full function. Returns list of (address, instruction, opcode_hex)."""
        output = pykd.dbgCommand(f"uf {address:#x}")
        lines = []
        for line in output.strip().splitlines():
            line = line.strip()
            if not line or line.startswith(";") or ":" not in line:
                continue
            parts = line.split(None, 1)
            if len(parts) >= 2:
                try:
                    addr = int(parts[0].rstrip(":"), 16)
                    instr = parts[1] if len(parts) > 1 else ""
                    # Read opcodes
                    try:
                        d = pykd.disasm(addr)
                        length = d.length()
                        opcode = self.read_memory(addr, length).hex().upper()
                    except Exception:
                        opcode = ""
                    lines.append((addr, instr, opcode))
                except ValueError:
                    continue
        return lines

    def get_registers(self) -> dict[str, int]:
        """Get all register values."""
        regs = {}
        for name in self._register_names():
            try:
                regs[name.upper()] = pykd.reg(name)
            except Exception:
                pass
        return regs

    def set_register(self, name: str, value: int) -> None:
        """Set a register value."""
        pykd.dbgCommand(f"r {name}={value:#x}")

    def set_breakpoint(self, address: int, bp_type: str = "soft") -> int:
        """Set a breakpoint. Returns the breakpoint ID."""
        if bp_type == "hard":
            bp_id = pykd.setBp(address, 1, pykd.breakpointAccess)
        elif bp_type == "memory":
            bp_id = pykd.setBp(address, self.pointer_size, pykd.breakpointAccess)
        else:
            bp_id = pykd.setBp(address)
        self._breakpoints[address] = bp_id
        return bp_id

    def list_breakpoints(self) -> list[dict]:
        """List all active breakpoints."""
        from crewdbg_lib.utils import parse_bl_output
        output = pykd.dbgCommand("bl")
        return parse_bl_output(output)

    def remove_breakpoint(self, address: int) -> bool:
        """Remove a breakpoint by address."""
        bp_id = self._breakpoints.pop(address, None)
        if bp_id is not None:
            pykd.removeBp(bp_id)
            return True
        # Try to find by listing
        for bp in self.list_breakpoints():
            from crewdbg_lib.utils import hex_to_addr
            bp_addr = hex_to_addr(bp["address"])
            if bp_addr == address:
                pykd.removeBp(bp["id"])
                return True
        return False

    def get_modules(self) -> list[dict]:
        """List all loaded modules."""
        from crewdbg_lib.utils import parse_lm_output
        output = pykd.dbgCommand("lm")
        return parse_lm_output(output)

    def get_module(self, name: str) -> dict | None:
        """Get detailed module information."""
        try:
            mod = pykd.module(name)
            result = {
                "name": mod.name(),
                "base": mod.begin(),
                "size": mod.size(),
                "end": mod.end(),
            }
            # Get section info via !dh
            try:
                dh_output = pykd.dbgCommand(f"!dh {name} -s")
                sections = []
                for line in dh_output.strip().splitlines():
                    if "SECTION HEADER" in line:
                        continue
                    parts = line.strip().split()
                    if len(parts) >= 4 and parts[0].startswith("."):
                        sections.append({
                            "name": parts[0],
                            "size": parts[1] if len(parts) > 1 else "0",
                        })
                result["sections"] = sections
            except Exception:
                result["sections"] = []

            # Get DLL characteristics for ASLR/DEP/SafeSEH
            try:
                dh_full = pykd.dbgCommand(f"!dh {name}")
                result["aslr"] = "DYNAMIC_BASE" in dh_full
                result["dep"] = "NX_COMPAT" in dh_full
                result["safeseh"] = "NO_SEH" not in dh_full and "SAFE_SEH" in dh_full
            except Exception:
                result["aslr"] = False
                result["dep"] = False
                result["safeseh"] = False

            return result
        except Exception:
            return None

    def find_symbol(self, address: int) -> str | None:
        """Resolve an address to the nearest symbol."""
        try:
            return pykd.findSymbol(address)
        except Exception:
            return None

    def find_module_by_address(self, address: int) -> str | None:
        """Find which module contains an address."""
        try:
            sym = pykd.findSymbol(address)
            if sym and "!" in sym:
                return sym.split("!")[0]
        except Exception:
            pass
        return None

    def step_into(self) -> None:
        """Single step into (follows calls)."""
        pykd.trace()  # PyKD: trace = step-into

    def step_over(self) -> None:
        """Step over (doesn't follow calls)."""
        pykd.step()  # PyKD: step = step-over

    def go(self) -> None:
        """Continue execution."""
        pykd.go()

    def pause(self) -> None:
        """Break into the debugger."""
        pykd.breakin()

    def eval_expression(self, expression: str) -> int:
        """Evaluate a debugger expression."""
        return pykd.expr(expression)

    def get_seh_chain(self) -> list[dict]:
        """Get the SEH exception handler chain."""
        from crewdbg_lib.utils import parse_exchain_output
        try:
            output = pykd.dbgCommand("!exchain")
            return parse_exchain_output(output)
        except Exception:
            return []

    def get_heap_info(self) -> list[dict]:
        """Get heap information."""
        try:
            output = pykd.dbgCommand("!heap -s")
            heaps = []
            for line in output.strip().splitlines():
                parts = line.strip().split()
                if len(parts) >= 2:
                    try:
                        addr = int(parts[0], 16)
                        heaps.append({
                            "heap_address": f"0x{addr:X}",
                            "info": " ".join(parts[1:]),
                        })
                    except ValueError:
                        continue
            return heaps
        except Exception:
            return []

    def get_function_name(self, address: int) -> str:
        """Get the function name at an address."""
        sym = self.find_symbol(address)
        return sym if sym else f"sub_{address:X}"

    def run_command(self, command: str) -> str:
        """Execute an arbitrary WinDbg command and return output."""
        return pykd.dbgCommand(command)

    def analyze_crash(self) -> str:
        """Run !analyze -v and return the output."""
        return pykd.dbgCommand("!analyze -v")

    def list_threads(self) -> str:
        """List all threads."""
        return pykd.dbgCommand("~*")

    def switch_thread(self, thread_id: int) -> str:
        """Switch to a thread."""
        return pykd.dbgCommand(f"~{thread_id}s")

    def dump_type(self, type_name: str, address: int) -> str:
        """Dump a typed structure."""
        return pykd.dbgCommand(f"dt {type_name} {address:#x}")

    def log(self, message: str) -> None:
        """Log a message to the WinDbg output window."""
        pykd.dprintln(message)
