"""WinDbg script for submitting analysis requests to CrewDBG.

Usage (from WinDbg command bar):
    !py crewdbg_windbg.py analyze Find buffer overflow in this function
    !py crewdbg_windbg.py exploit Build ROP chain for DEP bypass
    !py crewdbg_windbg.py malware Trace API calls and identify C2
    !py crewdbg_windbg.py vuln Characterize the crash and assess exploitability
    !py crewdbg_windbg.py status

Requires PyKD to be loaded: .load pykd
"""

import json
import sys
import os
import urllib.request
import urllib.error

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import pykd
from crewdbg_config import CREWDBG_SERVER_URL, REQUEST_TIMEOUT

CREW_TYPE_MAP = {
    "analyze": "general",
    "exploit": "exploit",
    "malware": "malware",
    "vuln": "vuln",
    "general": "general",
}


def _get_debugger_context() -> dict:
    """Gather current debugger state as context for the crew."""
    context = {}
    try:
        is_64 = pykd.is64bitSystem()
        ip_reg = "rip" if is_64 else "eip"
        sp_reg = "rsp" if is_64 else "esp"
        bp_reg = "rbp" if is_64 else "ebp"

        regs_names = (
            ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp", "rip",
             "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]
            if is_64 else
            ["eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp", "eip"]
        )

        context["registers"] = {}
        for name in regs_names:
            try:
                context["registers"][name.upper()] = f"0x{pykd.reg(name):X}"
            except Exception:
                pass

        ip_val = pykd.reg(ip_reg)
        context["eip"] = f"0x{ip_val:X}"
        context["esp"] = f"0x{pykd.reg(sp_reg):X}"
        context["ebp"] = f"0x{pykd.reg(bp_reg):X}"
        context["arch"] = "x64" if is_64 else "x86"

        # Current instruction
        try:
            d = pykd.disasm(ip_val)
            context["current_instruction"] = d.instruction()
        except Exception:
            pass

        # Current module
        try:
            sym = pykd.findSymbol(ip_val)
            if sym and "!" in sym:
                context["current_module"] = sym.split("!")[0]
        except Exception:
            pass

    except Exception as e:
        context["error"] = str(e)

    return context


def _post_json(url: str, data: dict, timeout: int = REQUEST_TIMEOUT) -> dict:
    """POST JSON data and return parsed response."""
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        payload,
        {"Content-Type": "application/json"},
    )
    response = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(response.read().decode("utf-8"))


def main():
    args = sys.argv[1:] if len(sys.argv) > 1 else pykd.getArgs().split() if hasattr(pykd, "getArgs") else []

    if not args:
        pykd.dprintln("[CrewDBG] Usage: !py crewdbg_windbg.py <analyze|exploit|malware|vuln|status> [prompt]")
        return

    subcommand = args[0].lower()

    # Status check
    if subcommand == "status":
        try:
            response = urllib.request.urlopen(f"{CREWDBG_SERVER_URL}/status", timeout=10)
            result = json.loads(response.read().decode("utf-8"))
            pykd.dprintln(f"[CrewDBG] Server: {result.get('server', 'unknown')}")
            pykd.dprintln(f"[CrewDBG] Bridge: {'connected' if result.get('bridge_connected') else 'disconnected'}")
            pdfs = result.get("uploaded_pdfs", [])
            if pdfs:
                pykd.dprintln(f"[CrewDBG] Knowledge PDFs: {len(pdfs)}")
                for pdf in pdfs:
                    pykd.dprintln(f"[CrewDBG]   - {pdf}")
        except Exception as e:
            pykd.dprintln(f"[CrewDBG] Server not reachable: {e}")
        return

    # Analysis commands
    crew_type = CREW_TYPE_MAP.get(subcommand)
    if crew_type is None:
        pykd.dprintln(f"[CrewDBG] Unknown command: {subcommand}")
        pykd.dprintln("[CrewDBG] Available: analyze, exploit, malware, vuln, status")
        return

    prompt = " ".join(args[1:])
    if not prompt:
        pykd.dprintln("[CrewDBG] Please provide a prompt after the command")
        return

    context = _get_debugger_context()
    pykd.dprintln(f"[CrewDBG] Sending '{crew_type}' analysis request...")
    pykd.dprintln(f"[CrewDBG] Prompt: {prompt}")
    pykd.dprintln(f"[CrewDBG] Context: IP={context.get('eip', 'N/A')} ({context.get('arch', '?')})")

    try:
        payload = {
            "prompt": prompt,
            "crew_type": crew_type,
            "context": context,
        }
        result = _post_json(f"{CREWDBG_SERVER_URL}/analyze", payload)

        if result.get("success"):
            pykd.dprintln("[CrewDBG] === Analysis Result ===")
            for line in result["output"].split("\n"):
                pykd.dprintln(f"[CrewDBG] {line}")
            pykd.dprintln("[CrewDBG] === End Result ===")
        else:
            pykd.dprintln(f"[CrewDBG] Analysis failed: {result.get('output', 'Unknown error')}")

    except urllib.error.URLError as e:
        pykd.dprintln(f"[CrewDBG] Failed to reach server: {e}")
    except Exception as e:
        pykd.dprintln(f"[CrewDBG] Error: {e}")


if __name__ == "__main__":
    main()
