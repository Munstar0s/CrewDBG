"""PyCommand for interacting with crewAI from within Immunity Debugger.

Usage:
    !crewdbg analyze "Find buffer overflow in this function"
    !crewdbg exploit "Build ROP chain for DEP bypass"
    !crewdbg malware "Trace API calls and identify C2 endpoints"
    !crewdbg vuln "Characterize the crash at current EIP"
    !crewdbg status
"""

import immlib
import json
import urllib2

# Configuration
CREWAI_SERVER_URL = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 300

DESC = "Send analysis prompts to crewAI agents for AI-powered debugging assistance"

CREW_TYPE_MAP = {
    "analyze": "general",
    "exploit": "exploit",
    "malware": "malware",
    "vuln": "vuln",
    "general": "general",
}


def _get_debugger_context(imm):
    """Gather current debugger state as context for the crew."""
    context = {}
    try:
        regs = imm.getRegs()
        context["registers"] = dict((k, "0x%08X" % v) for k, v in regs.items())
        context["eip"] = "0x%08X" % regs["EIP"]
        context["esp"] = "0x%08X" % regs["ESP"]
        context["ebp"] = "0x%08X" % regs["EBP"]

        # Current instruction
        op = imm.disasm(regs["EIP"])
        if op:
            context["current_instruction"] = op.getDisasm()

        # Current module
        mod = imm.findModuleByAddress(regs["EIP"])
        if mod:
            context["current_module"] = mod.getName()

    except Exception as e:
        context["error"] = str(e)

    return context


def _post_json(url, data, timeout=REQUEST_TIMEOUT):
    """POST JSON data and return parsed response."""
    payload = json.dumps(data)
    req = urllib2.Request(
        url,
        payload,
        {"Content-Type": "application/json"}
    )
    response = urllib2.urlopen(req, timeout=timeout)
    return json.loads(response.read())


def main(args):
    imm = immlib.Debugger()

    if not args:
        imm.log("[CrewDBG] Usage: !crewdbg <analyze|exploit|malware|vuln|status> [prompt]")
        return "[CrewDBG] No subcommand provided"

    subcommand = args[0].lower()

    # Status check
    if subcommand == "status":
        try:
            result = json.loads(
                urllib2.urlopen(CREWAI_SERVER_URL + "/status", timeout=10).read()
            )
            imm.log("[CrewDBG] Server: %s" % result.get("server", "unknown"))
            imm.log("[CrewDBG] Bridge: %s" % ("connected" if result.get("bridge_connected") else "disconnected"))
            pdfs = result.get("uploaded_pdfs", [])
            if pdfs:
                imm.log("[CrewDBG] Knowledge PDFs: %d" % len(pdfs))
                for pdf in pdfs:
                    imm.log("[CrewDBG]   - %s" % pdf)
            return "[CrewDBG] Status check complete"
        except Exception as e:
            imm.log("[CrewDBG] Server not reachable: %s" % str(e))
            return "[CrewDBG] Server not reachable"

    # Analysis commands
    crew_type = CREW_TYPE_MAP.get(subcommand)
    if crew_type is None:
        imm.log("[CrewDBG] Unknown command: %s" % subcommand)
        imm.log("[CrewDBG] Available: analyze, exploit, malware, vuln, status")
        return "[CrewDBG] Unknown command: %s" % subcommand

    # Build prompt from remaining args
    prompt = " ".join(args[1:])
    if not prompt:
        imm.log("[CrewDBG] Please provide a prompt after the command")
        return "[CrewDBG] No prompt provided"

    # Gather context
    context = _get_debugger_context(imm)
    imm.log("[CrewDBG] Sending '%s' analysis request..." % crew_type)
    imm.log("[CrewDBG] Prompt: %s" % prompt)
    imm.log("[CrewDBG] Context: EIP=%s" % context.get("eip", "N/A"))

    # Send to crewAI server
    try:
        payload = {
            "prompt": prompt,
            "crew_type": crew_type,
            "context": context,
        }
        result = _post_json(CREWAI_SERVER_URL + "/analyze", payload)

        if result.get("success"):
            imm.log("[CrewDBG] === Analysis Result ===")
            for line in result["output"].split("\n"):
                imm.log("[CrewDBG] %s" % line)
            imm.log("[CrewDBG] === End Result ===")
        else:
            imm.log("[CrewDBG] Analysis failed: %s" % result.get("output", "Unknown error"))

        return "[CrewDBG] Analysis complete"

    except urllib2.URLError as e:
        imm.log("[CrewDBG] Failed to reach server: %s" % str(e))
        return "[CrewDBG] Server error: %s" % str(e)
    except Exception as e:
        imm.log("[CrewDBG] Error: %s" % str(e))
        return "[CrewDBG] Error: %s" % str(e)
