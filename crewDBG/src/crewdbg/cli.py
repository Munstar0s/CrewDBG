"""CLI entry point for the CrewDBG server."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import yaml


def _load_settings() -> dict:
    settings_path = Path(__file__).parent / "config" / "settings.yaml"
    if settings_path.exists():
        with open(settings_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="crewdbg",
        description="CrewDBG Plugin - AI-powered binary analysis",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # serve command
    serve_parser = subparsers.add_parser("serve", help="Start the crewAI API server")
    serve_parser.add_argument("--host", default=None, help="Server host (default: from settings)")
    serve_parser.add_argument("--port", type=int, default=None, help="Server port (default: from settings)")
    serve_parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")

    # status command
    subparsers.add_parser("status", help="Check bridge and server status")

    args = parser.parse_args()

    if args.command == "serve":
        settings = _load_settings()
        server_cfg = settings.get("server", {})
        host = args.host or os.environ.get("CREWDBG_HOST", server_cfg.get("host", "0.0.0.0"))
        port = args.port or int(os.environ.get("CREWDBG_PORT", server_cfg.get("port", 8000)))

        import uvicorn
        print(f"Starting CrewDBG server on {host}:{port}")
        print("Bridge expected at: 127.0.0.1:9100")
        print("Endpoints:")
        print("  POST /analyze        - Submit analysis prompts")
        print("  POST /knowledge/upload - Upload PDF knowledge files")
        print("  GET  /status         - Check server and bridge status")
        print()
        uvicorn.run(
            "crewdbg.server:app",
            host=host,
            port=port,
            reload=args.reload,
        )

    elif args.command == "status":
        from crewdbg.tools.bridge_client import BridgeClient
        settings = _load_settings()
        bridge_cfg = settings.get("bridge", {})
        bridge = BridgeClient(
            host=bridge_cfg.get("host", "127.0.0.1"),
            port=bridge_cfg.get("port", 9100),
        )
        connected = bridge.is_connected()
        print(f"Bridge ({bridge.host}:{bridge.port}): {'CONNECTED' if connected else 'NOT CONNECTED'}")
        if connected:
            status = bridge.status()
            print(f"  EIP: {status.get('eip', 'N/A')}")
            regs = status.get("registers", {})
            for reg, val in sorted(regs.items()):
                print(f"  {reg}: {val}")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
