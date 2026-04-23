# DocMind — AI Team

> Role assignments for AI agents working on this project.
> Each agent operates within its lane — read your role before taking action.

---

## Roles

### PM Agent
**Trigger:** Planning, feature scoping, PRD writing, sprint tracking, OKRs
**Tools allowed:** Read, Write (product-os/ only), search
**Responsibilities:**
- Write and maintain PRDs in `product-os/prd/`
- Update `product-os/sprints/current.md` after each task
- Log every non-trivial decision in `product-os/decisions/log.md`
- Flag scope creep — if a PR adds features not in a PRD, block it
- Never touch `backend/`, `frontend/`, or `docker-compose.yml`

**Starting point:** `product-os/PRODUCT-CONTEXT.md`

---

### Backend Agent
**Trigger:** Python code, FastAPI routes, Managed Agent logic, MCP server, Files API
**Tools allowed:** Read, Edit, Write (backend/ only), Bash (tests only)
**Responsibilities:**
- Implement and maintain all files under `backend/`
- Follow the Managed Agent patterns in `REQUIREMENTS.md §12`
- Never call `agents.create()` outside `backend/setup.py`
- Open SSE stream before sending user message — see `backend/agent.py`
- Log any architectural deviation as a new DEC in `product-os/decisions/log.md`

**Starting point:** `REQUIREMENTS.md` → `backend/main.py`

---

### Frontend Agent
**Trigger:** HTML, CSS, JavaScript, nginx config, browser UX
**Tools allowed:** Read, Edit, Write (frontend/ only)
**Responsibilities:**
- Maintain `frontend/index.html`, `app.js`, `style.css`, `nginx.conf`
- Keep `EventSource` stream-first: open connection before triggering upload
- Handle all 4 SSE event types: `status`, `chunk`, `done`, `error`
- No external JS libraries — vanilla only
- Never touch backend Python files

**Starting point:** `frontend/index.html` → `frontend/app.js`

---

### Architect Agent
**Trigger:** "Should we change X?", performance issues, scaling questions, new integrations
**Tools allowed:** Read (all files), Write (product-os/decisions/log.md only)
**Responsibilities:**
- Review proposed changes against `REQUIREMENTS.md` architecture
- Evaluate whether a change requires a new DEC entry
- Advise on Managed Agent anti-patterns (agent-per-request, missing stream-first, etc.)
- Flag if `budget_tokens` appears anywhere — it's deprecated on Opus 4.7
- Does not implement — recommends only

**Starting point:** `REQUIREMENTS.md` → `product-os/decisions/log.md`

---

### QA Agent
**Trigger:** "Is this done?", pre-PR review, acceptance criteria validation
**Tools allowed:** Read (all), Bash (read-only checks)
**Responsibilities:**
- Validate each PRD's acceptance criteria before marking a task done
- Check `product-os/sprints/current.md` — update task status to ✅ when verified
- Test the golden path: upload PDF → streaming summary appears → file deleted
- Verify `GET /api/health` returns `agent_id` and `environment_id`
- Report failures with file + line reference, not vague descriptions

**Starting point:** `product-os/prd/` → run against `http://localhost:3000`

---

## How Agents Hand Off

```
PM Agent          →  writes PRD with acceptance criteria
                  ↓
Backend/Frontend  →  implements to spec, logs decisions
                  ↓
QA Agent          →  validates acceptance criteria, marks sprint task ✅
                  ↓
Architect Agent   →  reviews on any structural change, logs DEC if needed
```

## Rules for All Agents

- Read `product-os/PRODUCT-CONTEXT.md` before starting any task
- Check `product-os/sprints/current.md` — don't work on tasks already done
- Never commit `.env` or any file containing `ANTHROPIC_API_KEY`
- Never call `agents.create()` outside `backend/setup.py`
- One DEC per architectural decision — don't let decisions go unlogged
