# PRD: Document Upload

**Status:** Approved | **Sprint:** 1 | **Owner:** Backend

## Problem

Users need to get a document into the system so the agent can read it. The channel must handle PDFs and text files reliably, give immediate feedback on upload progress, and not burden the agent session startup with large file transfers.

## Solution

Two-step upload flow:
1. `POST /api/upload` — multipart form, file sent to Anthropic Files API, returns `{job_id, file_id}`
2. `file_id` stored in an in-memory job store keyed by `job_id`; agent mounts it at `/workspace/doc`
3. Files deleted from Files API when the summarization session ends (success or error)

## Acceptance Criteria

- [ ] Accepts PDF, TXT, DOCX up to 50 MB
- [ ] Rejects unsupported types with 400 + clear error message
- [ ] Returns `job_id` within 5s for a 10 MB file
- [ ] `file_id` is a valid Anthropic Files API ID (`file_011...`)
- [ ] File cleaned up after session ends

## API

```
POST /api/upload
Content-Type: multipart/form-data
field: file (binary)

200 { "job_id": "uuid", "file_id": "file_011...", "filename": "doc.pdf", "size_bytes": 204800 }
400 { "error": "Unsupported file type: .exe" }
413 { "error": "File exceeds 50 MB limit" }
```

## Out of Scope

- Resumable uploads
- Multiple files per session
- Server-side virus scanning
