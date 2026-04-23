"""
Managed Agent session logic.

Per-request flow:
  1. sessions.create() — mount uploaded file at /workspace/doc
  2. Open SSE stream BEFORE sending the user message (stream-first)
  3. sessions.events.send() — ask agent to summarize
  4. Stream agent.message events → yield SSE chunks
  5. Break on terminal session.status_idle or session.status_terminated
  6. Delete uploaded file from Files API (always, in finally block)
"""
import json
import os
from collections.abc import AsyncGenerator

import anthropic

SUMMARIZE_PROMPT = (
    "Read the document at /workspace/doc and produce a structured summary:\n"
    "1. Executive summary (≤ 150 words)\n"
    "2. Key points (5–10 bullets)\n"
    "3. Notable data, figures, or dates (if present)\n"
    "4. Suggested follow-up questions (3 max)\n\n"
    "Be concise. Do not invent information not in the document."
)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


async def stream_summary(file_id: str, filename: str) -> AsyncGenerator[str, None]:
    """
    Async generator that yields SSE-formatted strings.

    Yields:
      {"type": "status", "text": "..."}
      {"type": "chunk",  "text": "..."}
      {"type": "done",   "usage": {...}}
      {"type": "error",  "message": "..."}
    """
    client = get_client()
    agent_id = os.environ["AGENT_ID"]
    environment_id = os.environ["ENVIRONMENT_ID"]
    session_id: str | None = None

    try:
        yield _sse({"type": "status", "text": "Creating session…"})

        session = client.beta.sessions.create(
            agent=agent_id,
            environment_id=environment_id,
            title=f"Summarize {filename}",
            resources=[
                {
                    "type": "file",
                    "file_id": file_id,
                    "mount_path": "/workspace/doc",
                }
            ],
        )
        session_id = session.id
        yield _sse({"type": "status", "text": "Session started, reading document…"})

        # stream-first: open stream before sending message
        with client.beta.sessions.stream(session_id=session_id) as stream:
            client.beta.sessions.events.send(
                session_id=session_id,
                events=[
                    {
                        "type": "user.message",
                        "content": [{"type": "text", "text": SUMMARIZE_PROMPT}],
                    }
                ],
            )

            usage: dict = {}
            for event in stream:
                event_type = getattr(event, "type", None)

                if event_type == "agent.message":
                    for block in event.content:
                        if getattr(block, "type", None) == "text":
                            yield _sse({"type": "chunk", "text": block.text})

                elif event_type == "span.model_request_end":
                    mu = getattr(event, "model_usage", None)
                    if mu:
                        usage = {
                            "input_tokens": getattr(mu, "input_tokens", 0),
                            "output_tokens": getattr(mu, "output_tokens", 0),
                            "cache_read_input_tokens": getattr(mu, "cache_read_input_tokens", 0),
                        }

                elif event_type == "session.status_idle":
                    stop = getattr(event, "stop_reason", None)
                    stop_type = getattr(stop, "type", None) if stop else None
                    if stop_type != "requires_action":
                        break  # end_turn or retries_exhausted — terminal

                elif event_type == "session.status_terminated":
                    break

        yield _sse({"type": "done", "usage": usage})

    except anthropic.APIConnectionError as exc:
        yield _sse({"type": "error", "message": f"Connection error: {exc}"})
    except anthropic.APIStatusError as exc:
        yield _sse({"type": "error", "message": f"API error {exc.status_code}: {exc.message}"})
    except Exception as exc:
        yield _sse({"type": "error", "message": str(exc)})
    finally:
        # Clean up the uploaded file regardless of outcome
        from files import delete_document
        delete_document(file_id)
