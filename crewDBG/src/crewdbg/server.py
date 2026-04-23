"""FastAPI server for the CrewDBG plugin.

Accepts analysis prompts and PDF uploads, runs crews, and returns results.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from crewdbg.crews import (
    ExploitDevCrew,
    GeneralAnalysisCrew,
    MalwareAnalysisCrew,
    VulnAnalysisCrew,
)
from crewdbg.knowledge.manager import KnowledgeManager
from crewdbg.tools.bridge_client import BridgeClient


# Load settings
_SETTINGS_PATH = Path(__file__).parent / "config" / "settings.yaml"
_settings: dict = {}
if _SETTINGS_PATH.exists():
    with open(_SETTINGS_PATH) as f:
        _settings = yaml.safe_load(f) or {}


def _get_bridge_client() -> BridgeClient:
    bridge_cfg = _settings.get("bridge", {})
    return BridgeClient(
        host=os.environ.get("CREWDBG_BRIDGE_HOST", bridge_cfg.get("host", "127.0.0.1")),
        port=int(os.environ.get("CREWDBG_BRIDGE_PORT", bridge_cfg.get("port", 9100))),
        timeout=float(bridge_cfg.get("timeout", 30)),
    )


def _get_llm():
    """Create LLM instance from settings."""
    from crewai import LLM
    llm_cfg = _settings.get("llm", {})
    model = os.environ.get("CREWDBG_MODEL", llm_cfg.get("model", "gpt-4o"))
    return LLM(model=model)


# FastAPI app
app = FastAPI(
    title="CrewDBG",
    description="AI-powered binary analysis and exploit development via debugger bridge",
    version="0.1.0",
)

# Knowledge manager singleton
_knowledge_manager = KnowledgeManager(
    storage_path=_settings.get("knowledge", {}).get("storage_path", "./knowledge_db"),
    chunk_size=_settings.get("knowledge", {}).get("chunk_size", 4000),
    chunk_overlap=_settings.get("knowledge", {}).get("chunk_overlap", 200),
)

# Track uploaded PDFs
_uploaded_pdfs: list[str] = []


class AnalyzeRequest(BaseModel):
    prompt: str = Field(..., description="Analysis prompt describing what to do")
    crew_type: str = Field(
        default="general",
        description="Crew type: 'exploit', 'malware', 'vuln', or 'general'",
    )
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Current debugger context (registers, EIP, etc.)",
    )
    pdf_paths: list[str] = Field(
        default_factory=list,
        description="Paths to PDF files to use as knowledge",
    )


class AnalyzeResponse(BaseModel):
    output: str
    crew_type: str
    success: bool


class StatusResponse(BaseModel):
    server: str = "running"
    bridge_connected: bool
    uploaded_pdfs: list[str]


CREW_MAP = {
    "exploit": ExploitDevCrew,
    "malware": MalwareAnalysisCrew,
    "vuln": VulnAnalysisCrew,
    "general": GeneralAnalysisCrew,
}


@app.get("/status", response_model=StatusResponse)
async def status():
    """Check server status and bridge connectivity."""
    bridge = _get_bridge_client()
    return StatusResponse(
        bridge_connected=bridge.is_connected(),
        uploaded_pdfs=_uploaded_pdfs,
    )


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(request: AnalyzeRequest):
    """Run an analysis crew based on the prompt and crew type."""
    bridge = _get_bridge_client()

    if not bridge.is_connected():
        raise HTTPException(
            status_code=503,
            detail="debugger bridge server is not reachable. Start it with !crewdbg_bridge start",
        )

    crew_cls = CREW_MAP.get(request.crew_type)
    if crew_cls is None:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown crew type: {request.crew_type}. Use: {list(CREW_MAP.keys())}",
        )

    # Combine uploaded PDFs with request-specific PDFs
    all_pdfs = _uploaded_pdfs + request.pdf_paths
    llm = _get_llm()

    try:
        crew = crew_cls(
            bridge_client=bridge,
            pdf_paths=all_pdfs if all_pdfs else None,
            llm=llm,
        )
        result = crew.kickoff(
            prompt=request.prompt,
            context=json.dumps(request.context),
        )
        return AnalyzeResponse(
            output=result,
            crew_type=request.crew_type,
            success=True,
        )
    except Exception as e:
        return AnalyzeResponse(
            output=f"Analysis failed: {str(e)}",
            crew_type=request.crew_type,
            success=False,
        )


@app.post("/knowledge/upload")
async def upload_knowledge(files: list[UploadFile] = File(...)):
    """Upload PDF files to use as knowledge sources."""
    uploaded = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            continue
        # Save to temp directory
        tmp_dir = Path(tempfile.gettempdir()) / "crewdbg_knowledge"
        tmp_dir.mkdir(exist_ok=True)
        dest = tmp_dir / file.filename
        content = await file.read()
        dest.write_bytes(content)
        path = str(dest)
        if path not in _uploaded_pdfs:
            _uploaded_pdfs.append(path)
        uploaded.append(path)

    return {
        "uploaded": uploaded,
        "total_knowledge_pdfs": len(_uploaded_pdfs),
    }


@app.get("/knowledge/list")
async def list_knowledge():
    """List all loaded knowledge PDFs."""
    return {
        "pdfs": _uploaded_pdfs,
        "count": len(_uploaded_pdfs),
    }


@app.delete("/knowledge/clear")
async def clear_knowledge():
    """Clear all uploaded knowledge."""
    _uploaded_pdfs.clear()
    _knowledge_manager.clear_cache()
    return {"status": "cleared"}
