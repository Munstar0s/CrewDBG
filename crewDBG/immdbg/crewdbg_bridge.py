"""PyCommand to start/stop the crewAI bridge server inside Immunity Debugger.

Usage:
    !crewdbg_bridge start [port]
    !crewdbg_bridge stop
    !crewdbg_bridge status
"""

import immlib
import sys
import os

# Add the crewdbg_lib directory to the path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SCRIPT_DIR, "crewdbg_lib"))

from crewdbg_config import BRIDGE_PORT, BRIDGE_AUTH_TOKEN
from bridge_server import start_bridge, stop_bridge, _bridge_instance

DESC = "Start/stop the crewAI bridge server for AI-powered analysis"


def main(args):
    imm = immlib.Debugger()

    if not args:
        imm.log("[CrewDBG] Usage: !crewdbg_bridge start [port] | stop | status")
        return "[CrewDBG] No subcommand provided"

    subcommand = args[0].lower()

    if subcommand == "start":
        port = int(args[1]) if len(args) > 1 else BRIDGE_PORT
        token = BRIDGE_AUTH_TOKEN
        start_bridge(imm, port=port, auth_token=token)
        return "[CrewDBG] Bridge started on port %d" % port

    elif subcommand == "stop":
        stop_bridge(imm)
        return "[CrewDBG] Bridge stopped"

    elif subcommand == "status":
        if _bridge_instance is not None:
            imm.log("[CrewDBG] Bridge is running")
            return "[CrewDBG] Bridge is running"
        else:
            imm.log("[CrewDBG] Bridge is not running")
            return "[CrewDBG] Bridge is not running"

    else:
        imm.log("[CrewDBG] Unknown subcommand: %s" % subcommand)
        return "[CrewDBG] Unknown subcommand: %s" % subcommand
