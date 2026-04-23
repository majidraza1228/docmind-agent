# AGENTS.md — DocMind

> Automatically read by OpenAI Codex and Claude on every task/session.

## Project

**Project:** DocMind — AI document summarization service
**Stack:** Python 3.12, FastAPI, Anthropic Managed Agents (beta), FastMCP, Vanilla JS, nginx, Docker
**Repo layout:** `backend/` (agent service) · `frontend/` (static UI) · `product-os/` (PM docs)

## Environment Setup

```bash
cp .env.example .env                  # fill in ANTHROPIC_API_KEY
pip install -r backend/requirements.txt
python backend/setup.py               # one-time: creates Agent + Environment
docker-compose up --build             # starts frontend:3000 + backend:8000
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
2. Read `../REQUIREMENTS.md` for architecture constraints
3. Check `product-os/decisions/log.md` for relevant decisions

### While Working
- Commit after each logical unit: `feat(backend): add X`, `fix(frontend): handle Y`
- Run `docker-compose up --build` after backend changes to verify container starts

### Before Finishing
1. Verify `GET /api/health` returns 200
2. Upload a test document and confirm streaming summary appears
3. Log any new architectural decision in `product-os/decisions/log.md`

## Protected Paths

```
.env              ← never commit
backend/setup.py  ← do not call from hot path; one-time setup only
```

## Architecture Decisions

See `product-os/decisions/log.md`. Key decisions:
- DEC-001: Managed Agents over raw Messages API
- DEC-002: FastMCP for document tools sidecar
- DEC-003: Vanilla HTML/JS frontend
- DEC-004: Agent created once at startup, not per request
- DEC-005: Bash tool disabled on agent
