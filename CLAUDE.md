# DocMind-Agent — Claude Agent Instructions

## Read First

1. `product-os/PRODUCT-CONTEXT.md` — product brief, constraints, goals
2. `product-os/sprints/current.md` — active sprint tasks
3. `REQUIREMENTS.md` — full architecture, API contracts, best practices
4. `product-os/decisions/log.md` — relevant past decisions

## What This Project Is

**Stack:** Python 3.12, FastAPI, Anthropic Managed Agents (beta), FastMCP, Vanilla JS, nginx, Docker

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

## Protected Paths

```
.env              ← never commit
backend/setup.py  ← do not call from hot path; one-time setup only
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

## Coding Standards

- Type-annotate all Python functions; use `str | None` union syntax (Python 3.10+)
- No `print()` for logging — use `print(f"[module] ...")` for structured console output
- No hardcoded API keys or secrets — read from `os.environ`
- All new backend routes must have a docstring
- Match existing code style before adding abstractions

## Testing

- Manual end-to-end: upload a PDF via `http://localhost:3000`, verify streaming summary
- `GET http://localhost:8000/api/health` must return `{"status": "ok", ...}` before any test
- After session ends, verify `file_id` no longer exists in the Files API

## Task Lifecycle

### Before Writing Code
1. Read `product-os/PRODUCT-CONTEXT.md` and `product-os/sprints/current.md`
2. Read `REQUIREMENTS.md` for architecture constraints
3. Check `product-os/decisions/log.md` for relevant decisions

### While Working
- Commit after each logical unit: `feat(backend): add X`, `fix(frontend): handle Y`
- Run `docker-compose up --build` after backend changes to verify container starts

### Before Finishing
1. Verify `GET /api/health` returns 200
2. Upload a test document and confirm streaming summary appears
3. Log any new architectural decision in `product-os/decisions/log.md`

## Log Decisions

Add every non-trivial architectural decision to `product-os/decisions/log.md`.
