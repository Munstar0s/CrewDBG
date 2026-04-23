"""Request handlers for WinDbg bridge endpoints.

Each handler receives a WinDbgWrapper instance and a params dict,
and returns a dict that will be JSON-serialized as the response.
"""

from __future__ import annotations

from crewdbg_lib.utils import addr_to_hex, hex_to_addr, bytes_to_hex, hex_to_bytes, format_disasm
from crewdbg_lib.windbg_wrapper import WinDbgWrapper


def handle_status(dbg: WinDbgWrapper, params: dict) -> dict:
    """Return debugger status and current state."""
    regs = dbg.get_registers()
    ip = regs.get("RIP") or regs.get("EIP", 0)
    return {
        "status": "connected",
        "eip": addr_to_hex(ip, dbg.is_64bit),
        "registers": {k: addr_to_hex(v, dbg.is_64bit) for k, v in regs.items()},
        "arch": "x64" if dbg.is_64bit else "x86",
    }


def handle_memory_read(dbg: WinDbgWrapper, params: dict) -> dict:
    """Read bytes from a memory address."""
    address = hex_to_addr(params["address"])
    size = int(params.get("size", 256))
    try:
        data = dbg.read_memory(address, size)
    except Exception as e:
        return {"error": f"Failed to read memory at {params['address']}: {e}"}
    return {
        "address": params["address"],
        "size": size,
        "hex": bytes_to_hex(data),
        "ascii": "".join(chr(b) if 32 <= b < 127 else "." for b in data),
    }


def handle_memory_write(dbg: WinDbgWrapper, params: dict) -> dict:
    """Write bytes to a memory address."""
    address = hex_to_addr(params["address"])
    data = hex_to_bytes(params["data"])
    try:
        written = dbg.write_memory(address, data)
    except Exception as e:
        return {"error": f"Failed to write memory: {e}"}
    return {
        "address": params["address"],
        "bytes_written": written,
        "success": True,
    }


def handle_memory_search(dbg: WinDbgWrapper, params: dict) -> dict:
    """Search memory for a byte pattern."""
    pattern = hex_to_bytes(params["pattern"])
    results = dbg.search_memory(pattern)
    return {
        "pattern": params["pattern"],
        "matches": [addr_to_hex(a, dbg.is_64bit) for a in (results or [])],
        "count": len(results or []),
    }


def handle_disassemble(dbg: WinDbgWrapper, params: dict) -> dict:
    """Disassemble instructions at an address."""
    address = hex_to_addr(params["address"])
    count = int(params.get("count", 20))
    lines = []
    current = address
    for _ in range(count):
        try:
            instruction, size, opcode_hex = dbg.disassemble(current)
            lines.append(format_disasm(current, instruction, opcode_hex, dbg.is_64bit))
            current += size
        except Exception:
            break
    return {
        "address": params["address"],
        "count": len(lines),
        "disassembly": lines,
    }


def handle_disassemble_function(dbg: WinDbgWrapper, params: dict) -> dict:
    """Disassemble an entire function."""
    address = hex_to_addr(params["address"])
    func_lines = dbg.disassemble_function(address)
    if not func_lines:
        return {"error": f"No function found at {params['address']}"}

    lines = [format_disasm(addr, instr, opcode, dbg.is_64bit) for addr, instr, opcode in func_lines]
    func_name = dbg.get_function_name(address)
    return {
        "address": params["address"],
        "function_name": func_name,
        "count": len(lines),
        "disassembly": lines,
    }


def handle_breakpoint_set(dbg: WinDbgWrapper, params: dict) -> dict:
    """Set a breakpoint at an address."""
    address = hex_to_addr(params["address"])
    bp_type = params.get("bp_type", "soft")
    try:
        dbg.set_breakpoint(address, bp_type)
    except Exception as e:
        return {"error": f"Failed to set breakpoint: {e}"}
    return {"address": params["address"], "type": bp_type, "success": True}


def handle_breakpoint_list(dbg: WinDbgWrapper, params: dict) -> dict:
    """List all active breakpoints."""
    bps = dbg.list_breakpoints()
    return {"breakpoints": bps, "count": len(bps)}


def handle_breakpoint_remove(dbg: WinDbgWrapper, params: dict) -> dict:
    """Remove a breakpoint."""
    address = hex_to_addr(params["address"])
    removed = dbg.remove_breakpoint(address)
    return {"address": params["address"], "removed": removed}


def handle_registers_get(dbg: WinDbgWrapper, params: dict) -> dict:
    """Get all register values."""
    regs = dbg.get_registers()
    return {"registers": {k: addr_to_hex(v, dbg.is_64bit) for k, v in regs.items()}}


def handle_registers_set(dbg: WinDbgWrapper, params: dict) -> dict:
    """Set a register value."""
    register = params["register"].upper()
    value = hex_to_addr(params["value"])
    dbg.set_register(register, value)
    return {"register": register, "value": addr_to_hex(value, dbg.is_64bit), "success": True}


def handle_stack_analyze(dbg: WinDbgWrapper, params: dict) -> dict:
    """Analyze the current stack."""
    regs = dbg.get_registers()
    sp = regs.get("RSP") or regs.get("ESP", 0)
    depth = int(params.get("depth", 64))
    ptr_size = dbg.pointer_size

    try:
        stack_data = dbg.read_memory(sp, depth * ptr_size)
    except Exception:
        return {"error": "Failed to read stack"}

    entries = []
    for i in range(depth):
        offset = i * ptr_size
        raw = stack_data[offset:offset + ptr_size]
        value = int.from_bytes(raw, byteorder="little")

        entry = {
            "offset": f"+0x{i * ptr_size:04X}",
            "address": addr_to_hex(sp + i * ptr_size, dbg.is_64bit),
            "value": addr_to_hex(value, dbg.is_64bit),
        }

        module = dbg.find_module_by_address(value)
        if module:
            entry["module"] = module

        symbol = dbg.find_symbol(value)
        if symbol:
            entry["symbol"] = symbol

        entries.append(entry)

    return {
        "esp": addr_to_hex(sp, dbg.is_64bit),
        "depth": depth,
        "entries": entries,
    }


def handle_heap_analyze(dbg: WinDbgWrapper, params: dict) -> dict:
    """Analyze heap state."""
    heaps = dbg.get_heap_info()
    return {"heaps": heaps, "heap_count": len(heaps)}


def handle_seh_chain(dbg: WinDbgWrapper, params: dict) -> dict:
    """Walk the SEH chain."""
    chain = dbg.get_seh_chain()
    return {"seh_chain": chain, "length": len(chain)}


def handle_modules_list(dbg: WinDbgWrapper, params: dict) -> dict:
    """List all loaded modules with protection info."""
    modules = dbg.get_modules()
    # Enrich with ASLR/DEP/SafeSEH info
    for mod in modules:
        detail = dbg.get_module(mod["name"])
        if detail:
            mod["aslr"] = detail.get("aslr", False)
            mod["dep"] = detail.get("dep", False)
            mod["safeseh"] = detail.get("safeseh", False)
            mod["entry"] = addr_to_hex(detail.get("base", 0), dbg.is_64bit)
        else:
            mod["aslr"] = False
            mod["dep"] = False
            mod["safeseh"] = False
    return {"modules": modules, "count": len(modules)}


def handle_module_info(dbg: WinDbgWrapper, params: dict) -> dict:
    """Get detailed module information."""
    detail = dbg.get_module(params["module_name"])
    if detail is None:
        return {"error": f"Module '{params['module_name']}' not found"}
    detail["base"] = addr_to_hex(detail["base"], dbg.is_64bit)
    detail["end"] = addr_to_hex(detail.get("end", 0), dbg.is_64bit)
    return detail


def handle_search_instructions(dbg: WinDbgWrapper, params: dict) -> dict:
    """Search for instruction patterns (ROP gadgets)."""
    pattern = params["pattern"]
    module_name = params.get("module", None)

    results = []
    try:
        if module_name:
            mod = dbg.get_module(module_name)
            if mod:
                output = dbg.run_command(f"# {pattern} {mod['base']:#x} L{mod['size']:#x}")
                for line in output.strip().splitlines():
                    parts = line.strip().split(None, 1)
                    if len(parts) >= 2:
                        try:
                            addr = int(parts[0], 16)
                            results.append({
                                "address": addr_to_hex(addr, dbg.is_64bit),
                                "instruction": parts[1],
                            })
                        except ValueError:
                            continue
        else:
            # Search all non-ASLR modules
            for mod in dbg.get_modules():
                detail = dbg.get_module(mod["name"])
                if detail and not detail.get("aslr", True):
                    try:
                        output = dbg.run_command(
                            f"# {pattern} {detail['base']:#x} L{detail['size']:#x}"
                        )
                        for line in output.strip().splitlines():
                            parts = line.strip().split(None, 1)
                            if len(parts) >= 2:
                                try:
                                    addr = int(parts[0], 16)
                                    results.append({
                                        "address": addr_to_hex(addr, dbg.is_64bit),
                                        "instruction": parts[1],
                                        "module": mod["name"],
                                    })
                                except ValueError:
                                    continue
                    except Exception:
                        continue
    except Exception as e:
        return {"error": f"Search failed: {e}"}

    return {
        "pattern": pattern,
        "results": results[:500],
        "count": len(results),
        "truncated": len(results) > 500,
    }


def handle_search_strings(dbg: WinDbgWrapper, params: dict) -> dict:
    """Search for strings in memory/modules."""
    query = params["query"]
    module_name = params.get("module", None)
    results = []

    try:
        if module_name:
            mod = dbg.get_module(module_name)
            if mod:
                output = dbg.run_command(
                    f's -a {mod["base"]:#x} L{mod["size"]:#x} "{query}"'
                )
            else:
                return {"query": query, "results": [], "count": 0}
        else:
            output = dbg.run_command(f's -a 0 L?0x7FFFFFFF "{query}"')

        for line in output.strip().splitlines():
            parts = line.strip().split()
            if parts:
                try:
                    addr = int(parts[0], 16)
                    results.append({"address": addr_to_hex(addr, dbg.is_64bit)})
                except ValueError:
                    continue
    except Exception:
        pass

    return {"query": query, "results": results[:200], "count": len(results)}


def handle_step_into(dbg: WinDbgWrapper, params: dict) -> dict:
    """Single step into."""
    dbg.step_into()
    regs = dbg.get_registers()
    ip = regs.get("RIP") or regs.get("EIP", 0)
    return {"eip": addr_to_hex(ip, dbg.is_64bit), "action": "step_into"}


def handle_step_over(dbg: WinDbgWrapper, params: dict) -> dict:
    """Step over."""
    dbg.step_over()
    regs = dbg.get_registers()
    ip = regs.get("RIP") or regs.get("EIP", 0)
    return {"eip": addr_to_hex(ip, dbg.is_64bit), "action": "step_over"}


def handle_run(dbg: WinDbgWrapper, params: dict) -> dict:
    """Continue execution."""
    dbg.go()
    return {"action": "run", "status": "running"}


def handle_pause(dbg: WinDbgWrapper, params: dict) -> dict:
    """Pause execution."""
    dbg.pause()
    regs = dbg.get_registers()
    ip = regs.get("RIP") or regs.get("EIP", 0)
    return {"eip": addr_to_hex(ip, dbg.is_64bit), "action": "pause"}


def handle_eval(dbg: WinDbgWrapper, params: dict) -> dict:
    """Evaluate a debugger expression."""
    expression = params["expression"]
    try:
        value = dbg.eval_expression(expression)
        return {
            "expression": expression,
            "value": addr_to_hex(value, dbg.is_64bit) if isinstance(value, int) else str(value),
        }
    except Exception as e:
        return {"error": f"Failed to evaluate '{expression}': {e}"}


# --- WinDbg-specific bonus endpoints ---

def handle_analyze_crash(dbg: WinDbgWrapper, params: dict) -> dict:
    """Run WinDbg !analyze -v for automated crash analysis."""
    output = dbg.analyze_crash()
    return {"output": output}


def handle_threads_list(dbg: WinDbgWrapper, params: dict) -> dict:
    """List all threads."""
    output = dbg.list_threads()
    return {"output": output}


def handle_threads_switch(dbg: WinDbgWrapper, params: dict) -> dict:
    """Switch to a specific thread."""
    thread_id = int(params["thread_id"])
    output = dbg.switch_thread(thread_id)
    return {"thread_id": thread_id, "output": output}


def handle_symbols_resolve(dbg: WinDbgWrapper, params: dict) -> dict:
    """Resolve an address to a symbol."""
    address = hex_to_addr(params["address"])
    symbol = dbg.find_symbol(address)
    return {
        "address": params["address"],
        "symbol": symbol or "unknown",
    }


def handle_types_dump(dbg: WinDbgWrapper, params: dict) -> dict:
    """Dump a typed structure at an address."""
    type_name = params["type_name"]
    address = hex_to_addr(params["address"])
    output = dbg.dump_type(type_name, address)
    return {"type_name": type_name, "address": params["address"], "output": output}


# Route table mapping endpoints to handler functions
ROUTE_TABLE = {
    # Standard endpoints (shared with ImmDbg)
    "status":                handle_status,
    "memory/read":           handle_memory_read,
    "memory/write":          handle_memory_write,
    "memory/search":         handle_memory_search,
    "disassemble":           handle_disassemble,
    "disassemble/function":  handle_disassemble_function,
    "breakpoints/set":       handle_breakpoint_set,
    "breakpoints/list":      handle_breakpoint_list,
    "breakpoints/remove":    handle_breakpoint_remove,
    "registers/get":         handle_registers_get,
    "registers/set":         handle_registers_set,
    "stack/analyze":         handle_stack_analyze,
    "heap/analyze":          handle_heap_analyze,
    "seh/chain":             handle_seh_chain,
    "modules/list":          handle_modules_list,
    "modules/info":          handle_module_info,
    "search/instructions":   handle_search_instructions,
    "search/strings":        handle_search_strings,
    "execution/step_into":   handle_step_into,
    "execution/step_over":   handle_step_over,
    "execution/run":         handle_run,
    "execution/pause":       handle_pause,
    "eval":                  handle_eval,
    # WinDbg-specific bonus endpoints
    "analyze/crash":         handle_analyze_crash,
    "threads/list":          handle_threads_list,
    "threads/switch":        handle_threads_switch,
    "symbols/resolve":       handle_symbols_resolve,
    "types/dump":            handle_types_dump,
}
