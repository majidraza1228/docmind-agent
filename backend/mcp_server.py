"""
FastMCP document tools server.

Runs on port 9000 inside the backend container.
The Managed Agent connects via mcp_servers config.

Start standalone:
    python mcp_server.py

Or import and call start_mcp_server() to run in a background thread.
"""
import os
import threading
from pathlib import Path

from fastmcp import FastMCP

mcp = FastMCP("doctools")


@mcp.tool()
def get_document_metadata(file_path: str) -> dict:
    """Return word count, line count, size, and extension for a mounted document."""
    p = Path(file_path)
    if not p.exists():
        return {"error": f"File not found: {file_path}"}
    content = p.read_text(errors="replace")
    words = len(content.split())
    lines = content.count("\n") + 1
    return {
        "filename": p.name,
        "extension": p.suffix.lower(),
        "size_bytes": p.stat().st_size,
        "word_count": words,
        "line_count": lines,
        "estimated_pages": max(1, words // 250),
    }


@mcp.tool()
def chunk_document(file_path: str, max_chunk_words: int = 800) -> list[str]:
    """
    Split a text document into chunks of roughly max_chunk_words words.
    Useful for multi-pass summarization of very long documents.
    Returns a list of text chunks.
    """
    p = Path(file_path)
    if not p.exists():
        return [f"Error: file not found: {file_path}"]
    content = p.read_text(errors="replace")
    words = content.split()
    chunks = []
    for i in range(0, len(words), max_chunk_words):
        chunks.append(" ".join(words[i : i + max_chunk_words]))
    return chunks


@mcp.tool()
def detect_language(text_sample: str) -> str:
    """
    Detect the primary language of a text sample.
    Returns a BCP-47 language tag (e.g. 'en', 'fr', 'de').
    Uses simple heuristics — not a full NLP model.
    """
    sample = text_sample.lower()
    indicators = {
        "en": ["the", "and", "is", "in", "of", "to", "a"],
        "fr": ["le", "la", "les", "de", "du", "et", "est"],
        "de": ["der", "die", "das", "und", "ist", "in", "von"],
        "es": ["el", "la", "los", "de", "y", "en", "que"],
    }
    words = set(sample.split())
    scores = {lang: sum(1 for w in tokens if w in words) for lang, tokens in indicators.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "en"


def start_mcp_server() -> None:
    """Start the MCP server in a daemon background thread."""
    port = int(os.environ.get("MCP_SERVER_PORT", "9000"))

    def _run():
        mcp.run(transport="sse", host="0.0.0.0", port=port)

    t = threading.Thread(target=_run, daemon=True, name="mcp-server")
    t.start()
    print(f"[mcp] FastMCP server started on port {port}")


if __name__ == "__main__":
    port = int(os.environ.get("MCP_SERVER_PORT", "9000"))
    mcp.run(transport="sse", host="0.0.0.0", port=port)
