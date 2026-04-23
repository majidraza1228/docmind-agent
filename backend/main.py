"""
DocMind backend — FastAPI entrypoint.

Startup:
  - Validates required env vars (ANTHROPIC_API_KEY, AGENT_ID, ENVIRONMENT_ID)
  - Starts FastMCP server on port 9000 in a background thread

Routes:
  POST /api/upload          — receive file, upload to Files API, return job_id
  GET  /api/summarize/{id}  — SSE stream of agent summary
  GET  /api/health          — liveness check
"""
import os
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

import files as files_module
from agent import stream_summary
from mcp_server import start_mcp_server

# in-memory job store: { job_id: { file_id, filename, size_bytes } }
_jobs: dict[str, dict[str, Any]] = {}

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx"}
MAX_FILE_BYTES = 50 * 1024 * 1024

MIME_MAP = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    for var in ("ANTHROPIC_API_KEY", "AGENT_ID", "ENVIRONMENT_ID"):
        if not os.environ.get(var):
            raise RuntimeError(f"Required env var not set: {var}. Run backend/setup.py first.")
    start_mcp_server()
    yield


app = FastAPI(title="DocMind-Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "agent_id": os.environ.get("AGENT_ID"),
        "environment_id": os.environ.get("ENVIRONMENT_ID"),
    }


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> JSONResponse:
    # --- validate extension ---
    import pathlib
    ext = pathlib.Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type: {ext or '(none)'}. Allowed: PDF, TXT, DOCX")

    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "File exceeds 50 MB limit")
    if len(content) == 0:
        raise HTTPException(400, "File is empty")

    mime = MIME_MAP[ext]
    file_id = files_module.upload_document(file.filename, content, mime)
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"file_id": file_id, "filename": file.filename, "size_bytes": len(content)}

    return JSONResponse({"job_id": job_id, "file_id": file_id, "filename": file.filename, "size_bytes": len(content)})


@app.get("/api/summarize/{job_id}")
async def summarize(job_id: str) -> StreamingResponse:
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, f"Unknown job_id: {job_id}")

    # Remove from store — file cleanup happens inside stream_summary's finally block
    _jobs.pop(job_id, None)

    return StreamingResponse(
        stream_summary(job["file_id"], job["filename"]),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
