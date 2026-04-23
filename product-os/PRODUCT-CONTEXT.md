# DocMind — Product Context

> Read this first. Every agent working in this repo should start here.

## What We're Building

DocMind is a two-container AI service that summarizes documents uploaded through a browser UI. It is a **reference implementation** demonstrating Anthropic's latest agentic stack — Managed Agents, Files API, MCP, and Claude Opus 4.7 — in a production-shaped architecture. Future projects can clone this pattern and swap the summarization use case for their own.

## Who It's For

- **Primary:** Internal developers evaluating Managed Agents for production adoption
- **Secondary:** End users who want fast, structured document summaries

## Product Goals (Sprint 1)

| # | Goal | Success Metric |
|---|------|----------------|
| 1 | Upload any document and get a summary | Summary returned in < 30s for docs ≤ 20 pages |
| 2 | Streaming output — no spinner wait | First token streamed within 3s of session start |
| 3 | MCP server with 3 document tools | All 3 tools callable by agent during session |
| 4 | One-command local setup | `docker-compose up` → working app in < 2 min |

## What It Is Not

- Not a production SaaS — no auth, no user accounts, no rate limiting
- Not a multi-document system — one file per summarization session
- Not a persistent store — summaries are not saved after streaming ends

## Constraints

| Constraint | Detail |
|------------|--------|
| Platform | Anthropic Managed Agents (beta) — first-party only, not Bedrock/Vertex |
| Model | `claude-opus-4-7` — adaptive thinking; no `budget_tokens` |
| File size | ≤ 50 MB per upload |
| Languages | English documents only for Sprint 1 |
| Infrastructure | Local Docker only for Sprint 1 |

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Anthropic SDK (managed-agents beta), FastMCP
- **Frontend:** Vanilla HTML/JS, nginx
- **AI:** Claude Opus 4.7 via Managed Agents, Files API
- **MCP:** FastMCP server (sidecar in backend container, port 9000)

## Key Files

```
REQUIREMENTS.md               ← full architecture, API contracts, best practices
docmind/backend/setup.py      ← one-time agent + environment creation (run once)
docmind/backend/main.py       ← FastAPI entrypoint
docmind/backend/agent.py      ← Managed Agent session logic + SSE streaming
docmind/backend/mcp_server.py ← FastMCP document tools
docmind/docker-compose.yml    ← two-container wiring
```
