"""Utility functions for the WinDbg bridge (Python 3)."""

from __future__ import annotations


def addr_to_hex(addr: int, is_64bit: bool = False) -> str:
    """Convert an integer address to a hex string."""
    if is_64bit:
        return f"0x{addr:016X}"
    return f"0x{addr:08X}"


def hex_to_addr(hex_str: str) -> int:
    """Convert a hex string to an integer address."""
    return int(hex_str, 16)


def bytes_to_hex(data: bytes | list[int]) -> str:
    """Convert raw bytes or list of ints to a hex string."""
    if isinstance(data, (list, tuple)):
        return "".join(f"{b:02X}" for b in data)
    return data.hex().upper()


def hex_to_bytes(hex_str: str) -> bytes:
    """Convert a hex string to raw bytes."""
    hex_str = hex_str.replace(" ", "").replace("0x", "")
    return bytes.fromhex(hex_str)


def format_disasm(address: int, instruction: str, opcode_hex: str, is_64bit: bool = False) -> str:
    """Format a single disassembly line."""
    addr_str = addr_to_hex(address, is_64bit)
    return f"{addr_str}  {opcode_hex:<20s}  {instruction}"


def parse_lm_output(output: str) -> list[dict]:
    """Parse WinDbg 'lm' command output into module dicts."""
    modules = []
    for line in output.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("start") or line.startswith("---"):
            continue
        parts = line.split()
        if len(parts) >= 3:
            try:
                base = int(parts[0], 16)
                end = int(parts[1], 16)
                name = parts[2]
                modules.append({
                    "name": name,
                    "base": addr_to_hex(base, base > 0xFFFFFFFF),
                    "end": addr_to_hex(end, end > 0xFFFFFFFF),
                    "size": end - base,
                })
            except (ValueError, IndexError):
                continue
    return modules


def parse_bl_output(output: str) -> list[dict]:
    """Parse WinDbg 'bl' (breakpoint list) command output."""
    breakpoints = []
    for line in output.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 3:
            try:
                bp_id = int(parts[0])
                bp_type = parts[1]
                addr = int(parts[2], 16)
                breakpoints.append({
                    "id": bp_id,
                    "type": bp_type,
                    "address": addr_to_hex(addr, addr > 0xFFFFFFFF),
                })
            except (ValueError, IndexError):
                continue
    return breakpoints


def parse_exchain_output(output: str) -> list[dict]:
    """Parse WinDbg '!exchain' command output."""
    chain = []
    for line in output.strip().splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        parts = line.split(":")
        if len(parts) >= 2:
            try:
                addr_str = parts[0].strip().split()[-1]
                handler_info = parts[1].strip()
                addr = int(addr_str, 16)
                chain.append({
                    "handler": addr_to_hex(addr, addr > 0xFFFFFFFF),
                    "info": handler_info,
                })
            except (ValueError, IndexError):
                continue
    return chain
