"""Anthropic Files API wrapper — upload and delete documents."""
import os
import anthropic

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "text/plain",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx"}
MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB


def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def upload_document(filename: str, content: bytes, mime_type: str) -> str:
    """Upload document bytes to the Files API. Returns file_id."""
    client = get_client()
    uploaded = client.beta.files.upload(
        file=(filename, content, mime_type),
    )
    return uploaded.id


def delete_document(file_id: str) -> None:
    """Delete a file from the Files API (best-effort; logs on failure)."""
    try:
        client = get_client()
        client.beta.files.delete(file_id)
    except Exception as exc:
        print(f"[files] Warning: could not delete {file_id}: {exc}")
