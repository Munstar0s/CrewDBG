"""HTTP client for communicating with the debugger bridge server."""

from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import BaseModel, Field


class BridgeClient(BaseModel):
    """HTTP client that sends requests to the debugger bridge server."""

    host: str = Field(default="127.0.0.1", description="Bridge server host")
    port: int = Field(default=9100, description="Bridge server port")
    timeout: float = Field(default=30.0, description="Request timeout in seconds")
    auth_token: str | None = Field(default=None, description="Optional auth token")

    model_config = {"arbitrary_types_allowed": True}

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def call(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Make a POST request to the bridge server and return the JSON response."""
        url = f"{self.base_url}/{endpoint.strip('/')}"
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["X-Bridge-Token"] = self.auth_token

        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(url, json=params or {}, headers=headers)
            response.raise_for_status()
            return response.json()

    def status(self) -> dict[str, Any]:
        """Check bridge server health."""
        url = f"{self.base_url}/status"
        headers = {}
        if self.auth_token:
            headers["X-Bridge-Token"] = self.auth_token

        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()

    def is_connected(self) -> bool:
        """Check if the bridge server is reachable."""
        try:
            status = self.status()
            return status.get("status") == "connected"
        except Exception:
            return False
