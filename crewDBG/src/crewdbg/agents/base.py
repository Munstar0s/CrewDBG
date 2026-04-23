"""Base utilities for agent factories."""

from __future__ import annotations

import os
from pathlib import Path

import yaml


_CONFIG_DIR = Path(__file__).parent.parent / "config"
_agents_config: dict | None = None


def load_agents_config() -> dict:
    """Load and cache the agents.yaml configuration."""
    global _agents_config
    if _agents_config is None:
        config_path = _CONFIG_DIR / "agents.yaml"
        with open(config_path) as f:
            _agents_config = yaml.safe_load(f)
    return _agents_config
