# DocMind — Requirements & Architecture

> AI-powered document summarization service built on Anthropic's latest stack:
> Managed Agents (beta) + MCP server + Files API + Claude Opus 4.7.
> Two-container architecture: a browser-based upload UI and a Python agent service.

---

## 1. What This Project Is

DocMind lets users upload documents (PDF, TXT, DOCX) through a browser UI and receive
a streamed, AI-generated summary produced by a Claude Managed Agent that reads the file
via Anthropic's Files API. A FastMCP server running in the same container exposes
document-processing tools that the agent can invoke — making the architecture
fully composable for future tool additions.

### Design principles

| Principle | How it's applied |
|-----------|-----------------|
| Latest Anthropic stack | Managed Agents (`managed-agents-2026-04-01`), Files API, adaptive thinking |
| One agent, many sessions | Agent created once at startup; every upload creates a new session |
| MCP-first tooling | Document tools live in a FastMCP server so any MCP client can reuse them |
| Stream everything | All Claude output streamed via SSE — no polling, no full-response waits |
| Secrets stay host-side | API keys never enter the container; injected as env vars at runtime |

---

## 2. Tech Stack

| Layer | Choice | Why |
|-------|--------|-----|
| Backend runtime | Python 3.12 + FastAPI | Async-native; SSE support built-in |
| AI platform | Anthropic Managed Agents (beta) | Anthropic runs the agent loop and container orchestration |
| Model | `claude-opus-4-7` | Most capable; adaptive thinking; 1M context |
| MCP server | FastMCP (Python) | Minimal boilerplate; auto-generates MCP schemas from Python types |
| Files storage | Anthropic Files API | Persists uploads; referenced by `file_id` in agent sessions |
| Frontend | Vanilla HTML/CSS/JS | No build step; zero dependencies; works in any browser |
| Containerization | Docker + docker-compose | Two isolated containers; shared bridge network |

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Browser                                                             │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Container 1 — Frontend  (port 3000)                         │   │
│  │                                                              │   │
│  │  • Static HTML/CSS/JS served by nginx (or python -m http)    │   │
│  │  • Document upload form  → POST /api/upload                  │   │
│  │  • EventSource stream    ← GET  /api/summarize/{job_id}      │   │
│  └────────────────────────────────┬─────────────────────────────┘   │
└───────────────────────────────────│─────────────────────────────────┘
                                    │  HTTP (docker bridge)
┌───────────────────────────────────▼─────────────────────────────────┐
│  Container 2 — Agent Service  (port 8000)                           │
│                                                                      │
│  FastAPI                                                             │
│  ├── POST /api/upload     → upload to Anthropic Files API           │
│  │                          return { job_id, file_id }              │
│  └── GET  /api/summarize/{job_id}  → SSE stream                     │
│                                                                      │
│  Managed Agent (created ONCE at startup, stored in env vars)        │
│  ├── model: claude-opus-4-7 + adaptive thinking                     │
│  ├── tools: agent_toolset_20260401 (read, write, bash, web_fetch)   │
│  └── mcp_servers: [{ name: "doctools", url: "http://localhost:9000"}]│
│                                                                      │
│  Per-upload Session                                                  │
│  ├── resources: [{ type: "file", file_id, mount_path: /workspace/doc}]│
│  └── streams agent.message events → SSE to frontend               │
│                                                                      │
│  FastMCP Server  (port 9000, same container)                        │
│  ├── tool: get_document_metadata(file_id)                           │
│  ├── tool: chunk_document(file_id, chunk_size)                      │
│  └── tool: detect_language(text)                                    │
└─────────────────────────────────────────────────────────────────────┘
                           │
                    ┌──────▼──────────────────┐
                    │  Anthropic Platform      │
                    │  • Managed Agents API    │
                    │  • Files API             │
                    │  • Claude Opus 4.7       │
                    └─────────────────────────┘
```

---

## 4. Container Specs

### 4.1 Container 1 — Frontend (`frontend/`)

| Item | Value |
|------|-------|
| Base image | `nginx:alpine` |
| Port | `3000` |
| Contents | `index.html`, `app.js`, `style.css` |
| Env vars | `VITE_API_URL=http://localhost:8000` (build-time) |

**UI features:**
- Drag-and-drop + click-to-browse file picker (PDF, TXT, DOCX, max 50 MB)
- Progress indicator during upload
- Streaming text display as summary arrives (EventSource)
- Error state with friendly messages
- Copy-to-clipboard button on completed summary

### 4.2 Container 2 — Agent Service (`backend/`)

| Item | Value |
|------|-------|
| Base image | `python:3.12-slim` |
| Port (API) | `8000` |
| Port (MCP) | `9000` (internal only) |
| Key packages | `fastapi`, `uvicorn`, `anthropic`, `fastmcp`, `python-multipart` |
| Env vars | `ANTHROPIC_API_KEY`, `AGENT_ID`, `ENVIRONMENT_ID`, `MCP_SERVER_URL` |

**Startup sequence (one-time, not per-request):**
1. Check `AGENT_ID` env var — if missing, call `agents.create()` and print the ID
2. Check `ENVIRONMENT_ID` env var — if missing, call `environments.create()` and print the ID
3. Start FastMCP server on port 9000 (background thread)
4. Start FastAPI on port 8000

**Per-request sequence:**
1. `POST /api/upload` — receive multipart file, upload to Anthropic Files API, return `{ job_id, file_id }`
2. `GET /api/summarize/{job_id}` — open SSE response, create session with file mounted, stream events

---

## 5. API Contract

### POST `/api/upload`

Request: `multipart/form-data` with field `file`

Response `200`:
```json
{
  "job_id": "uuid-v4",
  "file_id": "file_011CNha...",
  "filename": "report.pdf",
  "size_bytes": 204800
}
```

### GET `/api/summarize/{job_id}`

Response: `text/event-stream`

```
data: {"type": "status", "text": "Session started"}

data: {"type": "chunk", "text": "This document covers..."}

data: {"type": "chunk", "text": " quarterly revenue trends..."}

data: {"type": "done", "usage": {"input_tokens": 4200, "output_tokens": 380}}

data: {"type": "error", "message": "..."}
```

### GET `/api/health`

Response `200`: `{ "status": "ok", "agent_id": "agent_abc123", "environment_id": "env_abc123" }`

---

## 6. Managed Agent Configuration

```python
# ONE-TIME SETUP — run once, save IDs to .env

agent = client.beta.agents.create(
    name="DocMind Summarizer",
    model="claude-opus-4-7",
    system="""You are a precise document summarization specialist.
When given a document at /workspace/doc, produce a structured summary with:
1. A one-paragraph executive summary (≤ 150 words)
2. Key points as a bulleted list (5–10 bullets)
3. Notable data, figures, or dates (if present)
4. Suggested follow-up questions (3 max)

Be concise. Use plain language. Do not invent information not in the document.""",
    tools=[
        {
            "type": "agent_toolset_20260401",
            "default_config": {"enabled": True},
            "configs": [
                {"name": "bash", "enabled": False},   # not needed for summarization
                {"name": "web_fetch", "enabled": False}  # no external calls
            ]
        },
        {"type": "mcp_toolset", "mcp_server_name": "doctools"}
    ],
    mcp_servers=[
        {"type": "url", "name": "doctools", "url": "http://localhost:9000/sse"}
    ]
)

environment = client.beta.environments.create(
    name="docmind-env",
    config={"type": "cloud", "networking": {"type": "unrestricted"}}
)
```

---

## 7. MCP Server Tools (`backend/mcp_server.py`)

```python
from fastmcp import FastMCP

mcp = FastMCP("doctools")

@mcp.tool()
def get_document_metadata(file_path: str) -> dict:
    """Return word count, page estimate, and detected file type for a mounted document."""
    ...

@mcp.tool()
def chunk_document(file_path: str, max_chunk_words: int = 1000) -> list[str]:
    """Split a large document into chunks for multi-pass summarization."""
    ...

@mcp.tool()
def detect_language(text: str) -> str:
    """Detect the primary language of a text sample. Returns BCP-47 tag (e.g. 'en', 'fr')."""
    ...
```

---

## 8. File Layout

```
docmind/
├── REQUIREMENTS.md           ← this file
├── CLAUDE.md                 ← project agent instructions
├── AGENTS.md                 ← Codex / multi-agent instructions (from template)
├── CONTEXT.md                ← live project state
├── docker-compose.yml        ← wires both containers
├── .env.example              ← ANTHROPIC_API_KEY, AGENT_ID, ENVIRONMENT_ID
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py               ← FastAPI app (startup + routes)
│   ├── agent.py              ← Managed Agent session logic + SSE streaming
│   ├── mcp_server.py         ← FastMCP server (document tools)
│   ├── files.py              ← Anthropic Files API wrapper
│   └── setup.py              ← one-time agent + environment creation script
│
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── index.html
│   ├── app.js                ← upload + SSE client logic
│   └── style.css
│
└── product-os/               ← PM layer (PRDs, decisions, sprint tracking)
    ├── PRODUCT-CONTEXT.md
    ├── prd/
    │   ├── document-upload.md
    │   └── summarization-stream.md
    ├── decisions/
    │   └── log.md
    └── sprints/
        └── current.md
```

---

## 9. Environment Variables

```bash
# Required at runtime (never bake into images)
ANTHROPIC_API_KEY=sk-ant-...

# Set after running backend/setup.py once
AGENT_ID=agent_abc123
ENVIRONMENT_ID=env_abc123

# Optional tuning
MAX_FILE_SIZE_MB=50
SUMMARY_MAX_TOKENS=2000
MCP_SERVER_PORT=9000
```

---

## 10. docker-compose.yml (skeleton)

```yaml
version: "3.9"
services:
  frontend:
    build: ./frontend
    ports:
      - "3000:80"
    environment:
      - API_URL=http://backend:8000
    depends_on:
      - backend

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - AGENT_ID=${AGENT_ID}
      - ENVIRONMENT_ID=${ENVIRONMENT_ID}
    env_file:
      - .env
```

---

## 11. Development Setup

```bash
# 1. Clone and enter the project
git clone https://github.com/<org>/docmind && cd docmind

# 2. Create .env from example and fill in your API key
cp .env.example .env

# 3. Run one-time setup (creates Agent + Environment, prints IDs)
cd backend && pip install -r requirements.txt
python setup.py          # prints AGENT_ID and ENVIRONMENT_ID — add to .env

# 4. Start both containers
docker-compose up --build

# 5. Open browser
open http://localhost:3000
```

---

## 12. Best Practices (reusable for future projects)

### Managed Agent patterns

| Rule | Why |
|------|-----|
| Create agent once, store ID in `.env` | `agents.create()` is setup, not a hot path. Calling it per-request creates orphaned agents |
| Pin agent version at session creation | `{type: "agent", id: AGENT_ID, version: N}` prevents a mid-day agent update from changing live sessions |
| Open SSE stream BEFORE sending the user message | Stream only delivers events after it opens — send after stream or race conditions drop early events |
| Break on `session.status_terminated` OR `session.status_idle` with non-`requires_action` stop_reason | Bare `session.status_idle` fires transiently (e.g. waiting on tool confirmation); only break on terminal states |
| Use adaptive thinking (`thinking: {type: "adaptive"}`) | Let Claude decide when to think; `budget_tokens` is deprecated on Opus 4.6+ |

### Files API patterns

| Rule | Why |
|------|-----|
| Upload once, mount by `file_id` | Don't re-upload the same file per session — Files API persists for 29 days |
| Delete files after session ends | Prevents accumulating storage; call `files.delete(file_id)` in a finally block |
| Validate file size/type before uploading | Max 500 MB per file; reject early to avoid API errors |

### Streaming patterns

| Rule | Why |
|------|-----|
| Use `text/event-stream` with `data:` prefix | Native EventSource works without libraries; reconnects automatically |
| Always send a `done` or `error` event to close the stream | Clients need a terminal signal; don't leave SSE connections hanging |
| Catch `anthropic.APIConnectionError` and emit `error` event | Network drops are common in long-running streams |

### MCP server patterns

| Rule | Why |
|------|-----|
| Run MCP server as a separate process/thread in the same container | Agent needs an HTTP endpoint; FastMCP's `run("sse")` handles this |
| Keep MCP tools stateless | Tools should not hold shared mutable state — each call is independent |
| Declare only tools the agent actually uses | Unused tools add noise to context; use `default_config: {enabled: false}` + allowlist |

### Security patterns

| Rule | Why |
|------|-----|
| Never put `ANTHROPIC_API_KEY` in a Dockerfile or image layer | Keys baked into images are leaked via `docker history` and registry pushes |
| Validate file MIME type server-side, not just extension | Extensions can be spoofed; check actual magic bytes |
| Limit bash tool access | DocMind disables `bash` on the agent — summaries don't need shell access |

---

## 13. Reference Links

| Resource | URL |
|----------|-----|
| Anthropic Managed Agents docs | `https://platform.claude.com/docs/en/managed-agents/overview.md` |
| Files API docs | `https://platform.claude.com/docs/en/build-with-claude/files.md` |
| FastMCP docs | `https://gofastmcp.com` |
| Agentic dev template | `https://github.com/majidraza1228/agentic-dev-template` |
| AI Products OS hub | `https://github.com/majidraza1228/ai-products-os` |
| Python SDK repo | `https://github.com/anthropics/anthropic-sdk-python` |
