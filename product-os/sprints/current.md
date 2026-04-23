# Sprint 1 — DocMind Foundation

**Dates:** 2026-04-22 → 2026-05-06
**Goal:** Working two-container demo: upload a PDF, get a streamed summary

## Tasks

| # | Task | Status |
|---|------|--------|
| 1 | REQUIREMENTS.md | ✅ Done |
| 2 | product-os PM layer | ✅ Done |
| 3 | `backend/setup.py` — one-time agent + env creation | ✅ Done |
| 4 | `backend/main.py` — FastAPI routes | ✅ Done |
| 5 | `backend/agent.py` — session + SSE stream | ✅ Done |
| 6 | `backend/mcp_server.py` — FastMCP tools | ✅ Done |
| 7 | `backend/files.py` — Files API wrapper | ✅ Done |
| 8 | Frontend (index.html, app.js, style.css) | ✅ Done |
| 9 | docker-compose.yml + Dockerfiles | ✅ Done |
| 10 | Manual end-to-end test | 🔲 Todo (Human) |

## Definition of Done

- [ ] `docker-compose up --build` succeeds
- [ ] `GET /api/health` returns agent_id and environment_id
- [ ] Upload a PDF via browser → streaming summary appears
- [ ] No orphaned agents/files after session ends
