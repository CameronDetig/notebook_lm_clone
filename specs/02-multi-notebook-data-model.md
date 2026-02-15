# 02 — Multi-Notebook Data Model

> Each user owns multiple isolated notebooks; each notebook has its own
> sources, vector index, chat history, and artifacts.

## Status

Implemented — all CRUD operations and data isolation verified via tests.

## Overview

A "notebook" is the core organizational unit. It is a self-contained workspace
where a user uploads documents, chats with them via RAG, and generates
artifacts. Notebooks are fully isolated from one another — they share nothing.

## Requirements

1. **MUST** support multiple notebooks per user.
2. **MUST** assign each notebook a unique ID (UUID4).
3. **MUST** store a notebook index (`index.json`) that lists all notebooks
   for a given user.
4. **MUST** isolate each notebook's data: uploads, extracted sources, Chroma
   index, chat history, and artifacts.
5. **MUST** support creating and deleting notebooks.
6. **SHOULD** support renaming notebooks.
7. **MUST** record a `created_at` timestamp for each notebook.
8. **SHOULD** record an `updated_at` timestamp, refreshed on any write
   operation within the notebook.

## Technical Design

### Notebook Lifecycle

```
Create notebook
  → Generate UUID4
  → Add entry to index.json
  → Create subdirectory tree

Delete notebook
  → Remove entry from index.json
  → Delete the notebook's directory tree recursively

Rename notebook
  → Update the `name` field in index.json
  → No filesystem rename needed (directories use the UUID, not the name)
```

## Data Model

### `index.json` Schema

```json
{
  "notebooks": [
    {
      "id": "uuid4-string",
      "name": "Human-readable notebook name",
      "created_at": "ISO 8601 timestamp",
      "updated_at": "ISO 8601 timestamp"
    }
  ]
}
```

### On-Disk Layout (per notebook)

```
/data/users/<hf_username>/
  notebooks/
    index.json
    <notebook_id>/
      uploads/               # Raw uploaded files
      sources/               # Extracted plain-text files
      chroma/                # ChromaDB persistent directory
      chat/
        messages.jsonl       # Append-only chat log
      artifacts/
        reports/             # Generated .md reports
        quizzes/             # Generated .md quizzes
        podcasts/            # Generated .md scripts + .mp3 audio
```

### Chat Message Schema (`messages.jsonl`)

Each line is a JSON object:

```json
{
  "role": "user | assistant",
  "content": "message text",
  "citations": [],
  "timestamp": "ISO 8601"
}
```

For assistant messages, `citations` is an array of:

```json
{
  "source_name": "filename or URL title",
  "source_type": "pdf | pptx | txt | url",
  "loc": "page 3 | slide 5 | url",
  "snippet": "relevant chunk text"
}
```

## API / Interface

```python
@dataclass
class NotebookMeta:
    id: str
    name: str
    created_at: str
    updated_at: str

def list_notebooks(username: str) -> list[NotebookMeta]:
    """Return all notebooks for the user."""

def create_notebook(username: str, name: str) -> NotebookMeta:
    """Create a new notebook with the given name. Return its metadata."""

def delete_notebook(username: str, notebook_id: str) -> None:
    """Delete a notebook and all its data."""

def rename_notebook(username: str, notebook_id: str, new_name: str) -> None:
    """Rename an existing notebook."""
```

## Dependencies

- Spec 01 (authentication) — provides the `username`.
- Spec 03 (storage service) — implements all the filesystem operations
  described here.

## Acceptance Criteria

- [x] A new user starts with an empty notebook list.
- [x] Creating a notebook adds an entry to `index.json` and creates the
      directory tree.
- [x] Deleting a notebook removes the entry and the entire directory.
- [x] Renaming a notebook changes the name in `index.json` without moving
      files.
- [x] Two notebooks for the same user have completely separate Chroma
      indexes, chat histories, and artifact folders.
- [x] Notebook IDs are UUIDs and are not reused after deletion.

## Open Questions

_None._
