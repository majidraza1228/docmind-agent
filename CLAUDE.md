# DocMind — Claude Agent Instructions

## Read First

1. `product-os/PRODUCT-CONTEXT.md` — product brief, constraints, goals
2. `product-os/sprints/current.md` — active sprint tasks
3. `../REQUIREMENTS.md` — full architecture, API contracts, best practices

## What This Project Is

Two-container AI service: frontend UI (nginx) + backend agent service (FastAPI + Managed Agents + FastMCP). Documents uploaded via browser are summarized by a Claude Opus 4.7 Managed Agent that reads the file via Anthropic's Files API and streams the summary back.

## Key Rules

- **Never call `agents.create()` in the hot path.** `backend/setup.py` does it once. Store `AGENT_ID` in `.env`.
- **Open the SSE stream BEFORE sending `user.message`** — see `backend/agent.py:stream_summary`.
- **Break only on terminal session states** — `session.status_idle` with `stop_reason.type != "requires_action"`, or `session.status_terminated`.
- **Always delete the uploaded file** in the `finally` block of `stream_summary`.
- **No `budget_tokens`** — use `thinking: {type: "adaptive"}` on Opus 4.7 (configured on the agent).

## File Map

```
backend/setup.py      ← ONE-TIME: creates agent + environment, prints IDs
backend/main.py       ← FastAPI routes + startup
backend/agent.py      ← Managed Agent session + SSE generator
backend/mcp_server.py ← FastMCP tools (metadata, chunk, detect_language)
backend/files.py      ← Files API upload/delete
frontend/index.html   ← upload UI
frontend/app.js       ← EventSource client
docker-compose.yml    ← wires both containers
```

## Setup

```bash
cp .env.example .env
# add ANTHROPIC_API_KEY to .env

pip install -r backend/requirements.txt
python backend/setup.py      # prints AGENT_ID and ENVIRONMENT_ID — add to .env

docker-compose up --build
open http://localhost:3000
```

## Log Decisions

Add every non-trivial architectural decision to `product-os/decisions/log.md`.
