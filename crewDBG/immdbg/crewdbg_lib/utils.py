"""Utility functions for the ImmDbg bridge (Python 2.7 compatible)."""


def addr_to_hex(addr):
    """Convert an integer address to a hex string."""
    return "0x%08X" % addr


def hex_to_addr(hex_str):
    """Convert a hex string to an integer address."""
    return int(hex_str, 16)


def bytes_to_hex(data):
    """Convert raw bytes to a hex string."""
    return "".join("%02X" % ord(b) for b in data)


def hex_to_bytes(hex_str):
    """Convert a hex string to raw bytes."""
    hex_str = hex_str.replace(" ", "").replace("0x", "")
    return "".join(chr(int(hex_str[i:i+2], 16)) for i in range(0, len(hex_str), 2))


def format_disasm(address, instruction, opcode_hex):
    """Format a single disassembly line."""
    return "0x%08X  %-20s  %s" % (address, opcode_hex, instruction)


def safe_read_string(imm, address, max_len=256):
    """Safely read a null-terminated string from memory."""
    try:
        data = imm.readMemory(address, max_len)
        if data:
            null_pos = data.find("\x00")
            if null_pos >= 0:
                return data[:null_pos]
            return data
    except Exception:
        pass
    return ""
