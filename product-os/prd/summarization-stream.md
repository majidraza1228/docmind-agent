# PRD: Summarization Stream

**Status:** Approved | **Sprint:** 1 | **Owner:** Backend + Frontend

## Problem

Document summaries from Claude can take 10–30 seconds. A blocking endpoint would time out in browsers and feel slow. Users need to see output appear progressively.

## Solution

Server-Sent Events (SSE) endpoint that:
1. Creates a Managed Agent session with the uploaded file mounted at `/workspace/doc`
2. Opens the event stream BEFORE sending the user message (stream-first pattern)
3. Translates `agent.message` events to SSE `chunk` payloads
4. Terminates on `session.status_idle` (end_turn) or `session.status_terminated`
5. Always emits a terminal `done` or `error` event

## Agent Prompt

```
Read the document at /workspace/doc and produce a structured summary:
1. Executive summary (≤ 150 words)
2. Key points (5–10 bullets)
3. Notable data, figures, or dates (if any)
4. Suggested follow-up questions (3 max)
```

## SSE Event Schema

```
data: {"type": "status", "text": "Session started"}
data: {"type": "chunk",  "text": "...streaming text..."}
data: {"type": "done",   "usage": {"input_tokens": N, "output_tokens": N}}
data: {"type": "error",  "message": "..."}
```

## Acceptance Criteria

- [ ] First `chunk` event arrives within 3s of GET request
- [ ] Text displays progressively in browser
- [ ] Stream terminates cleanly; client `EventSource` closes on `done`/`error`
- [ ] File deleted from Files API after session
- [ ] Concurrent uploads don't interfere (separate `job_id`)

## Out of Scope

- Summary persistence / history
- Cancel in-progress stream
