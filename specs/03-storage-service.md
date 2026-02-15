# 03 — Storage Service

> A thin Python module that owns all filesystem operations, path resolution,
> and data isolation — so the rest of the app never constructs paths directly.

## Status

Implemented — `storage/service.py` + `storage/exceptions.py`, fully tested.

## Overview

The storage service is the **only** layer that touches the filesystem for
user data. It resolves paths, enforces isolation between users and notebooks,
and provides a clean API for every read/write the application needs. This
prevents path-traversal bugs and keeps Gradio callbacks free of filesystem
logic.

## Requirements

1. **MUST** resolve all user/notebook paths relative to a configurable base
   directory (default: `/data/users/`).
2. **MUST** validate that resolved paths do not escape the base directory
   (path traversal protection).
3. **MUST** provide functions for every filesystem operation the app needs
   (see API below).
4. **MUST** create directories on-demand when writing files (no manual
   `mkdir` elsewhere in the code).
5. **MUST** handle concurrent access safely — at minimum, file writes should
   be atomic (write-to-temp-then-rename) for `index.json`.
6. **SHOULD** raise clear, typed exceptions (e.g., `NotebookNotFoundError`)
   rather than raw `FileNotFoundError`.
7. **MUST NOT** be imported by, or depend on, Gradio or UI code.

## Technical Design

### Module Location

```
storage/
  __init__.py
  service.py        # Main StorageService class
  exceptions.py     # Custom exceptions
```

### Path Resolution

All public methods accept `(username, notebook_id, ...)` and internally
resolve to the correct absolute path:

```python
base / username / "notebooks" / notebook_id / ...
```

Before any read/write, the resolved path is checked:

```python
resolved.resolve().relative_to(self.base_dir.resolve())
```

If this raises `ValueError`, the operation is rejected.

### Atomic Writes for `index.json`

To prevent corruption on concurrent requests:

1. Write to a temporary file in the same directory.
2. `os.replace()` the temp file onto `index.json` (atomic on POSIX).

### Chroma Integration

The storage service does **not** manage the Chroma client itself. It only
provides the correct `persist_directory` path. The ingestion pipeline
(spec 04) and RAG pipeline (spec 05) create their own `ChromaDB` client
using that path.

## Data Model

See spec 02 for the full on-disk layout. The storage service implements
CRUD for that layout.

## API / Interface

```python
class StorageService:
    def __init__(self, base_dir: str = "/data/users"):
        ...

    # --- User ---
    def ensure_user_dir(self, username: str) -> Path:
        """Create user root + notebooks/ if needed. Return user root."""

    # --- Notebooks ---
    def list_notebooks(self, username: str) -> list[NotebookMeta]:
    def create_notebook(self, username: str, name: str) -> NotebookMeta:
    def delete_notebook(self, username: str, notebook_id: str) -> None:
    def rename_notebook(self, username: str, notebook_id: str, new_name: str) -> None:

    # --- Uploads ---
    def save_upload(self, username: str, notebook_id: str, filename: str, data: bytes) -> Path:
        """Save a raw uploaded file. Return its path."""
    def list_uploads(self, username: str, notebook_id: str) -> list[str]:

    # --- Sources (extracted text) ---
    def save_source(self, username: str, notebook_id: str, source_name: str, text: str) -> Path:
    def list_sources(self, username: str, notebook_id: str) -> list[str]:

    # --- Chroma ---
    def get_chroma_dir(self, username: str, notebook_id: str) -> Path:
        """Return the Chroma persist directory for this notebook."""

    # --- Chat ---
    def append_chat_message(self, username: str, notebook_id: str, message: dict) -> None:
        """Append a JSON line to messages.jsonl."""
    def load_chat_history(self, username: str, notebook_id: str) -> list[dict]:
        """Read all messages from messages.jsonl."""

    # --- Artifacts ---
    def save_artifact(self, username: str, notebook_id: str,
                      kind: str, filename: str, data: bytes | str) -> Path:
        """Save an artifact file. `kind` is 'reports', 'quizzes', or 'podcasts'."""
    def list_artifacts(self, username: str, notebook_id: str, kind: str) -> list[str]:
    def get_artifact_path(self, username: str, notebook_id: str,
                          kind: str, filename: str) -> Path:
```

### Custom Exceptions

```python
class StorageError(Exception): ...
class NotebookNotFoundError(StorageError): ...
class PathTraversalError(StorageError): ...
```

## Dependencies

- Python standard library (`pathlib`, `json`, `os`, `tempfile`, `uuid`)
- Spec 02 (data model) — defines the layout this service implements.

## Acceptance Criteria

- [x] `ensure_user_dir` creates the directory tree on first call and is
      idempotent on subsequent calls.
- [x] `create_notebook` / `delete_notebook` / `rename_notebook` correctly
      modify `index.json` and the filesystem.
- [x] `save_upload` writes the file to the correct notebook's `uploads/`
      directory.
- [x] `get_chroma_dir` returns the correct path and creates the directory if
      needed.
- [x] `append_chat_message` appends valid JSONL; `load_chat_history` reads
      it back correctly.
- [x] `save_artifact` and `list_artifacts` work for all three artifact kinds.
- [x] Attempting to access `../` or another user's directory raises
      `PathTraversalError`.
- [x] `index.json` writes are atomic (write + rename pattern).

## Open Questions

_None._
