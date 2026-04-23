# How Managed Agents Work in DocMind-Agent

This document explains how Anthropic's Managed Agents (beta) are used in this solution — what they are, why they were chosen, and how every piece of code connects to the concept.

---

## What Is a Managed Agent?

A **Managed Agent** is a persistent AI worker hosted on Anthropic's infrastructure. You define it once — its model, system prompt, and tools — and Anthropic runs the agentic execution loop for you.

Contrast this with the raw Messages API where you'd have to manually:
- Track conversation history
- Detect tool calls in responses
- Execute tools yourself
- Loop back until the model is done

With a Managed Agent, that loop runs on Anthropic's side. You just stream the output.

---

## The Three Building Blocks

### 1. Agent — the permanent worker definition

Created **once** in `backend/setup.py`. Never created per request.

```python
agent = client.beta.agents.create(
    name="DocMind-Agent Summarizer",
    model="claude-opus-4-7",
    system="You are a document summarization specialist...",
    tools=[
        {
            "type": "agent_toolset_20260401",   # built-in toolset
            "configs": [
                {"name": "bash",       "enabled": False},  # disabled — not needed
                {"name": "web_fetch",  "enabled": False},
                {"name": "web_search", "enabled": False},
            ],
        },
        {"type": "mcp_toolset", "mcp_server_name": "doctools"},  # our MCP tools
    ],
    mcp_servers=[
        {"type": "url", "name": "doctools", "url": "http://localhost:9000/sse"}
    ],
)
```

The resulting `AGENT_ID` is stored in `.env`. The agent persists on Anthropic's side — you never recreate it unless you want to change its definition.

**Why not create it per request?** Agents are expensive to provision and intended to be reused. Creating one per upload would be like spinning up a new server for every HTTP request.

---

### 2. Session — one conversation per document upload

Created **per request** in `backend/agent.py`. Each user upload gets its own isolated session.

```python
session = client.beta.sessions.create(
    agent=agent_id,              # which worker handles this session
    environment_id=environment_id,  # cloud sandbox it runs in
    title=f"Summarize {filename}",
    resources=[
        {
            "type": "file",
            "file_id": file_id,        # uploaded via Files API
            "mount_path": "/workspace/doc",  # visible to agent as a real file
        }
    ],
)
```

The uploaded document is **mounted into the session's workspace**. The agent can reference `/workspace/doc` as if it's a file on disk — no need to paste document content into the prompt.

Each session has its own:
- Isolated `/workspace/` directory
- Conversation history
- Tool call context

Two simultaneous uploads = two sessions, same agent, fully isolated.

---

### 3. Events — the communication channel

You talk to the session by sending events and reading the stream.

```python
# CRITICAL: open stream BEFORE sending the message
with client.beta.sessions.stream(session_id=session_id) as stream:
    client.beta.sessions.events.send(
        session_id=session_id,
        events=[{
            "type": "user.message",
            "content": [{"type": "text", "text": SUMMARIZE_PROMPT}],
        }]
    )

    for event in stream:
        if event.type == "agent.message":        # text output → forward to browser
            yield chunk
        elif event.type == "session.status_idle":  # loop finished
            break
        elif event.type == "session.status_terminated":
            break
```

The stream-first order matters. If you send the message before opening the stream, early events (tool calls, thinking blocks) are lost.

---

## The Agentic Loop (what happens inside)

After you send the `user.message`, the agent runs this loop autonomously — you never see or control it directly:

```
Agent receives prompt: "Read /workspace/doc and summarize"
        ↓
Agent calls: get_document_metadata("/workspace/doc")
        ↓
MCP returns: { word_count: 4200, estimated_pages: 17 }
        ↓
Agent decides: document is long, chunk it
        ↓
Agent calls: chunk_document("/workspace/doc")
        ↓
MCP returns: ["chunk 1...", "chunk 2...", ...]
        ↓
Agent reads chunks, thinks, writes structured summary
        ↓
Emits: agent.message event (the summary text)
        ↓
Emits: session.status_idle { stop_reason: end_turn }
```

Your `for event in stream` loop receives `agent.message` and forwards it to the browser as SSE chunks. It breaks when it sees `session.status_idle` with `stop_reason != "requires_action"`.

---

## What `requires_action` Means

`session.status_idle` does not always mean the agent is done. It has two modes:

| `stop_reason` | Meaning | What to do |
|---|---|---|
| `end_turn` | Agent finished naturally | Break — send `done` event |
| `retries_exhausted` | Tool calls failed too many times | Break — treat as done |
| `requires_action` | Agent is waiting for human input | **Don't break** — session resumes when you send another event |

DocMind-Agent is fully autonomous so `requires_action` never fires here, but the guard prevents premature termination if it ever did.

---

## The MCP Sidecar

The **FastMCP server** (`backend/mcp_server.py`) runs on port 9000 in the same container. It exposes three tools to the agent:

| Tool | Purpose |
|---|---|
| `get_document_metadata` | word count, page estimate, file type |
| `chunk_document` | split long docs into 800-word chunks |
| `detect_language` | identify document language |

These are registered on the agent at creation time via `mcp_servers`. The agent calls them autonomously when it decides they're useful — your code does not orchestrate this.

The MCP server is started in a background thread at FastAPI startup:

```python
# backend/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    start_mcp_server()   # port 9000, daemon thread
    yield
```

---

## File Lifecycle

```
Browser → POST /api/upload
              ↓
        files.py uploads to Anthropic Files API
              ↓
        returns file_id (stored in _jobs dict with job_id)
              ↓
Browser → GET /api/summarize/{job_id}
              ↓
        sessions.create() mounts file_id at /workspace/doc
              ↓
        agent reads and summarizes it
              ↓
        finally: files.delete(file_id)   ← always runs, even on error
```

The file is deleted in the `finally` block of `stream_summary` — guaranteed cleanup regardless of success or failure.

---

## Why Managed Agents vs Raw Messages API

| Concern | Raw Messages API | Managed Agent |
|---|---|---|
| Tool call loop | You write it | Anthropic runs it |
| Conversation history | You maintain it | Session maintains it |
| File access | Paste content into prompt | Mount via Files API |
| Parallel sessions | You manage state | Isolated per session |
| Adaptive thinking | Manual `thinking` block | Configured on agent |
| Scalability | Stateless, simple | Stateful, more capable |

For a document summarizer that may need multiple tool calls (metadata check → chunking → language detection → summarization), the Managed Agent handles the orchestration. Your FastAPI layer is just the HTTP interface on top.

---

## Key Files

| File | Role |
|---|---|
| `backend/setup.py` | Creates the Agent + Environment once |
| `backend/agent.py` | Creates sessions, streams events per request |
| `backend/mcp_server.py` | FastMCP tools the agent can call |
| `backend/files.py` | Upload/delete via Anthropic Files API |
| `backend/main.py` | FastAPI routes, starts MCP server |
