"""Request handlers for each ImmLib operation (Python 2.7 compatible).

Each handler receives the immlib.Debugger instance and a params dict,
and returns a dict that will be JSON-serialized as the response.
"""

from utils import addr_to_hex, hex_to_addr, bytes_to_hex, hex_to_bytes, format_disasm


def handle_status(imm, params):
    """Return debugger status and current state."""
    regs = imm.getRegs()
    return {
        "status": "connected",
        "eip": addr_to_hex(regs["EIP"]),
        "registers": dict((k, addr_to_hex(v)) for k, v in regs.items()),
    }


def handle_memory_read(imm, params):
    """Read bytes from a memory address."""
    address = hex_to_addr(params["address"])
    size = int(params.get("size", 256))
    data = imm.readMemory(address, size)
    if data is None:
        return {"error": "Failed to read memory at %s" % params["address"]}
    return {
        "address": params["address"],
        "size": size,
        "hex": bytes_to_hex(data),
        "ascii": "".join(
            c if 32 <= ord(c) < 127 else "." for c in data
        ),
    }


def handle_memory_write(imm, params):
    """Write bytes to a memory address."""
    address = hex_to_addr(params["address"])
    data = hex_to_bytes(params["data"])
    result = imm.writeMemory(address, data)
    return {
        "address": params["address"],
        "bytes_written": len(data),
        "success": result != 0,
    }


def handle_memory_search(imm, params):
    """Search memory for a byte pattern."""
    pattern = params["pattern"]
    results = imm.search(hex_to_bytes(pattern))
    return {
        "pattern": pattern,
        "matches": [addr_to_hex(addr) for addr in (results or [])],
        "count": len(results or []),
    }


def handle_disassemble(imm, params):
    """Disassemble instructions at an address."""
    address = hex_to_addr(params["address"])
    count = int(params.get("count", 20))
    lines = []
    current = address
    for _ in range(count):
        op = imm.disasm(current)
        if op is None:
            break
        opcode_hex = bytes_to_hex(imm.readMemory(current, op.getSize()))
        lines.append(format_disasm(current, op.getDisasm(), opcode_hex))
        current += op.getSize()
    return {
        "address": params["address"],
        "count": len(lines),
        "disassembly": lines,
    }


def handle_disassemble_function(imm, params):
    """Disassemble an entire function."""
    address = hex_to_addr(params["address"])
    func = imm.getFunction(address)
    if func is None:
        return {"error": "No function found at %s" % params["address"]}

    lines = []
    for bb_addr in func.getBasicBlocks():
        bb = func.getBasicBlock(bb_addr)
        current = bb.getStart()
        end = bb.getEnd()
        while current <= end:
            op = imm.disasm(current)
            if op is None:
                break
            opcode_hex = bytes_to_hex(imm.readMemory(current, op.getSize()))
            lines.append(format_disasm(current, op.getDisasm(), opcode_hex))
            current += op.getSize()

    return {
        "address": params["address"],
        "function_name": func.getName() or "sub_%08X" % address,
        "count": len(lines),
        "disassembly": lines,
    }


def handle_breakpoint_set(imm, params):
    """Set a breakpoint at an address."""
    address = hex_to_addr(params["address"])
    bp_type = params.get("bp_type", "soft")
    if bp_type == "hard":
        imm.setHardBreakpoint(address)
    elif bp_type == "memory":
        imm.setMemBreakpoint(address)
    else:
        imm.setBreakpoint(address)
    return {
        "address": params["address"],
        "type": bp_type,
        "success": True,
    }


def handle_breakpoint_list(imm, params):
    """List all active breakpoints."""
    bps = []
    for addr in imm.getAllBreakpoints():
        bps.append({"address": addr_to_hex(addr)})
    return {"breakpoints": bps, "count": len(bps)}


def handle_breakpoint_remove(imm, params):
    """Remove a breakpoint."""
    address = hex_to_addr(params["address"])
    imm.deleteBreakpoint(address)
    return {"address": params["address"], "removed": True}


def handle_registers_get(imm, params):
    """Get all register values."""
    regs = imm.getRegs()
    return {
        "registers": dict((k, addr_to_hex(v)) for k, v in regs.items()),
    }


def handle_registers_set(imm, params):
    """Set a register value."""
    register = params["register"].upper()
    value = hex_to_addr(params["value"])
    imm.setReg(register, value)
    return {
        "register": register,
        "value": addr_to_hex(value),
        "success": True,
    }


def handle_stack_analyze(imm, params):
    """Analyze the current stack."""
    regs = imm.getRegs()
    esp = regs["ESP"]
    depth = int(params.get("depth", 64))

    stack_data = imm.readMemory(esp, depth * 4)
    if stack_data is None:
        return {"error": "Failed to read stack"}

    entries = []
    for i in range(depth):
        offset = i * 4
        raw = stack_data[offset:offset+4]
        value = 0
        for j in range(4):
            value |= ord(raw[j]) << (j * 8)

        entry = {
            "offset": "+0x%04X" % (i * 4),
            "address": addr_to_hex(esp + i * 4),
            "value": addr_to_hex(value),
        }

        # Try to resolve the value to a module/symbol
        module = imm.findModuleByAddress(value)
        if module:
            entry["module"] = module.getName()

        entries.append(entry)

    return {
        "esp": addr_to_hex(esp),
        "depth": depth,
        "entries": entries,
    }


def handle_heap_analyze(imm, params):
    """Analyze heap state."""
    heaps = imm.getHeapsAddress()
    result = []
    for heap_addr in (heaps or []):
        heap = imm.getHeap(heap_addr)
        if heap:
            chunks = []
            for chunk in heap.getChunks(heap_addr):
                chunks.append({
                    "address": addr_to_hex(chunk.addr),
                    "size": chunk.size,
                    "flags": addr_to_hex(chunk.flags) if hasattr(chunk, "flags") else "N/A",
                })
                if len(chunks) >= 100:
                    break
            result.append({
                "heap_address": addr_to_hex(heap_addr),
                "chunk_count": len(chunks),
                "chunks": chunks,
            })
    return {"heaps": result, "heap_count": len(result)}


def handle_seh_chain(imm, params):
    """Walk the SEH chain."""
    seh_chain = []
    seh = imm.getSehChain()
    for entry in (seh or []):
        seh_entry = {
            "handler": addr_to_hex(entry[1]),
            "next": addr_to_hex(entry[0]),
        }
        module = imm.findModuleByAddress(entry[1])
        if module:
            seh_entry["module"] = module.getName()
            seh_entry["safeseh"] = module.isSafeSEH()
        seh_chain.append(seh_entry)
    return {"seh_chain": seh_chain, "length": len(seh_chain)}


def handle_modules_list(imm, params):
    """List all loaded modules with protection info."""
    modules = []
    for mod in imm.getAllModules().values():
        modules.append({
            "name": mod.getName(),
            "base": addr_to_hex(mod.getBaseAddress()),
            "size": mod.getSize(),
            "entry": addr_to_hex(mod.getEntry()),
            "aslr": mod.isASLR(),
            "dep": mod.isDEP(),
            "safeseh": mod.isSafeSEH(),
            "rebase": mod.isRebase(),
        })
    return {"modules": modules, "count": len(modules)}


def handle_module_info(imm, params):
    """Get detailed module information."""
    mod = imm.getModule(params["module_name"])
    if mod is None:
        return {"error": "Module '%s' not found" % params["module_name"]}

    sections = []
    for section in mod.getSections():
        sections.append({
            "name": section.getName(),
            "address": addr_to_hex(section.getBaseAddress()),
            "size": section.getSize(),
        })

    return {
        "name": mod.getName(),
        "path": mod.getPath(),
        "base": addr_to_hex(mod.getBaseAddress()),
        "size": mod.getSize(),
        "entry": addr_to_hex(mod.getEntry()),
        "aslr": mod.isASLR(),
        "dep": mod.isDEP(),
        "safeseh": mod.isSafeSEH(),
        "sections": sections,
    }


def handle_search_instructions(imm, params):
    """Search for instruction patterns (ROP gadgets)."""
    pattern = params["pattern"]
    module_name = params.get("module", None)

    results = []
    if module_name:
        mod = imm.getModule(module_name)
        if mod:
            search_results = mod.searchCommands(pattern)
            for result in (search_results or []):
                results.append({
                    "address": addr_to_hex(result[0]),
                    "instruction": result[1],
                })
    else:
        for mod in imm.getAllModules().values():
            if not mod.isASLR():
                search_results = mod.searchCommands(pattern)
                for result in (search_results or []):
                    results.append({
                        "address": addr_to_hex(result[0]),
                        "instruction": result[1],
                        "module": mod.getName(),
                    })

    return {
        "pattern": pattern,
        "results": results[:500],
        "count": len(results),
        "truncated": len(results) > 500,
    }


def handle_search_strings(imm, params):
    """Search for strings in memory/modules."""
    query = params["query"]
    module_name = params.get("module", None)
    results = []

    if module_name:
        mod = imm.getModule(module_name)
        if mod:
            found = mod.search(query.encode("ascii"))
            for addr in (found or []):
                results.append({"address": addr_to_hex(addr)})
    else:
        found = imm.search(query.encode("ascii"))
        for addr in (found or []):
            results.append({"address": addr_to_hex(addr)})

    return {
        "query": query,
        "results": results[:200],
        "count": len(results),
    }


def handle_step_into(imm, params):
    """Single step into."""
    imm.stepIn()
    regs = imm.getRegs()
    return {"eip": addr_to_hex(regs["EIP"]), "action": "step_into"}


def handle_step_over(imm, params):
    """Step over."""
    imm.stepOver()
    regs = imm.getRegs()
    return {"eip": addr_to_hex(regs["EIP"]), "action": "step_over"}


def handle_run(imm, params):
    """Continue execution."""
    imm.run()
    return {"action": "run", "status": "running"}


def handle_pause(imm, params):
    """Pause execution."""
    imm.pause()
    regs = imm.getRegs()
    return {"eip": addr_to_hex(regs["EIP"]), "action": "pause"}


def handle_eval(imm, params):
    """Evaluate a debugger expression."""
    expression = params["expression"]
    value = imm.getExpressionValue(expression)
    return {
        "expression": expression,
        "value": addr_to_hex(value) if isinstance(value, (int, long)) else str(value),
    }


# Route table mapping endpoints to handler functions
ROUTE_TABLE = {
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
}
