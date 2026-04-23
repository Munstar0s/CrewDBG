"""WinDbg script to start/stop the CrewDBG bridge server.

Usage (from WinDbg command bar):
    !py crewdbg_bridge.py start [port]
    !py crewdbg_bridge.py stop
    !py crewdbg_bridge.py status

Requires PyKD to be loaded: .load pykd
"""

import sys
import os

# Add this directory to path so we can import crewdbg_lib
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import pykd
from crewdbg_config import BRIDGE_PORT, BRIDGE_AUTH_TOKEN
from crewdbg_lib.bridge_server import start_bridge, stop_bridge, _bridge_instance


def main():
    args = sys.argv[1:] if len(sys.argv) > 1 else pykd.getArgs().split() if hasattr(pykd, "getArgs") else []

    if not args:
        pykd.dprintln("[CrewDBG] Usage: !py crewdbg_bridge.py start [port] | stop | status")
        return

    subcommand = args[0].lower()

    if subcommand == "start":
        port = int(args[1]) if len(args) > 1 else BRIDGE_PORT
        start_bridge(port=port, auth_token=BRIDGE_AUTH_TOKEN)

    elif subcommand == "stop":
        stop_bridge()

    elif subcommand == "status":
        if _bridge_instance is not None:
            pykd.dprintln("[CrewDBG] Bridge is running")
        else:
            pykd.dprintln("[CrewDBG] Bridge is not running")

    else:
        pykd.dprintln(f"[CrewDBG] Unknown subcommand: {subcommand}")


if __name__ == "__main__":
    main()
