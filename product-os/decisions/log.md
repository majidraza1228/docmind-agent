# DocMind — Architecture Decision Log

## DEC-001 — Anthropic Managed Agents over raw Messages API

**Date:** 2026-04-22 | **Status:** Accepted

Use `client.beta.agents` + `client.beta.sessions` rather than the raw Messages API with a manual tool loop.

**Why:** Anthropic runs the agent loop and container orchestration. Built-in context compaction, prompt caching, and per-session file mounts via Files API. SSE event stream aligns with streaming requirement.

**Trade-off:** Beta, first-party only. If project ever needs Bedrock/Vertex, migrate to raw API + tool use.

---

## DEC-002 — FastMCP for document tools

**Date:** 2026-04-22 | **Status:** Accepted

Use FastMCP (Python) to expose document tools (metadata, chunking, language detection) as an MCP server on port 9000 inside the backend container.

**Why:** Auto-generates MCP schemas from Python type annotations. Runs as a lightweight SSE server in the same container — no extra deployment.

**Trade-off:** FastMCP is third-party. If it diverges from the MCP spec, pin or fork. Alternative: Anthropic's official Python MCP SDK (more stable, more verbose).

---

## DEC-003 — Vanilla HTML/JS frontend

**Date:** 2026-04-22 | **Status:** Accepted

Plain HTML, CSS, JS — no build step.

**Why:** This is a backend-focused reference implementation. Zero build-step means contributors can modify and reload instantly. nginx:alpine serves statics with no node_modules.

**Trade-off:** Not suitable for a complex production UI. Migrate to React/Vue if state management or routing is needed.

---

## DEC-004 — Agent created once at startup, not per request

**Date:** 2026-04-22 | **Status:** Accepted

`backend/setup.py` creates the Managed Agent and Environment once. IDs stored in `.env`. Hot path only calls `sessions.create()`.

**Why:** `agents.create()` on every request accumulates orphaned agents and adds latency. Documented Anthropic anti-pattern.

---

## DEC-005 — Disable bash tool on the agent

**Date:** 2026-04-22 | **Status:** Accepted

Agent disables `bash` via `configs: [{name: "bash", enabled: false}]`.

**Why:** Summarization doesn't need shell commands. Removing bash reduces attack surface against prompt-injecting documents.
