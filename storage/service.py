"""
Storage service — the single layer that owns all filesystem operations.

All user/notebook paths are resolved relative to a configurable base directory.
Path traversal is blocked. Directories are created on demand.
"""

import json
import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from storage.exceptions import NotebookNotFoundError, PathTraversalError


@dataclass
class NotebookMeta:
    id: str
    name: str
    created_at: str
    updated_at: str


# Subdirectories created inside every new notebook.
_NOTEBOOK_SUBDIRS = [
    "uploads",
    "sources",
    "chroma",
    "chat",
    "artifacts/reports",
    "artifacts/quizzes",
    "artifacts/podcasts",
]


class StorageService:
    """Filesystem abstraction for all user and notebook data."""

    def __init__(self, base_dir: str = "/data/users") -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Path helpers
    # ------------------------------------------------------------------

    def _safe_resolve(self, *parts: str) -> Path:
        """
        Join *parts* onto ``base_dir``, resolve, and verify the result
        stays inside ``base_dir``.  Raises ``PathTraversalError`` on
        escape attempts (../, absolute paths, percent-encoded tricks).
        """
        for part in parts:
            if ".." in part or part.startswith("/"):
                raise PathTraversalError(
                    f"Illegal path component: {part!r}"
                )
            if "%" in part:
                raise PathTraversalError(
                    f"Percent-encoded path component rejected: {part!r}"
                )

        target = (self.base_dir / Path(*parts)).resolve()

        # Belt-and-suspenders: even after the string checks above, make sure
        # the resolved path is truly under base_dir.
        try:
            target.relative_to(self.base_dir)
        except ValueError:
            raise PathTraversalError(
                f"Resolved path {target} escapes base {self.base_dir}"
            )

        return target

    def _user_dir(self, username: str) -> Path:
        return self._safe_resolve(username)

    def _notebooks_dir(self, username: str) -> Path:
        return self._safe_resolve(username, "notebooks")

    def _index_path(self, username: str) -> Path:
        return self._safe_resolve(username, "notebooks", "index.json")

    def _notebook_dir(self, username: str, notebook_id: str) -> Path:
        return self._safe_resolve(username, "notebooks", notebook_id)

    # ------------------------------------------------------------------
    # Index file helpers (atomic read / write)
    # ------------------------------------------------------------------

    def _read_index(self, username: str) -> list[dict]:
        path = self._index_path(username)
        if not path.exists():
            return []
        with open(path, "r") as f:
            data = json.load(f)
        return data.get("notebooks", [])

    def _write_index(self, username: str, notebooks: list[dict]) -> None:
        """Atomic write: write to temp file then os.replace."""
        path = self._index_path(username)
        path.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump({"notebooks": notebooks}, f, indent=2)
            os.replace(tmp, str(path))
        except BaseException:
            # Clean up temp file on failure
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ------------------------------------------------------------------
    # User
    # ------------------------------------------------------------------

    def ensure_user_dir(self, username: str) -> Path:
        """Create ``<base>/<username>/notebooks/`` if needed. Return user root."""
        user_dir = self._user_dir(username)
        notebooks_dir = self._notebooks_dir(username)
        user_dir.mkdir(parents=True, exist_ok=True)
        notebooks_dir.mkdir(parents=True, exist_ok=True)
        return user_dir

    # ------------------------------------------------------------------
    # Notebooks
    # ------------------------------------------------------------------

    def list_notebooks(self, username: str) -> list[NotebookMeta]:
        entries = self._read_index(username)
        return [
            NotebookMeta(
                id=e["id"],
                name=e["name"],
                created_at=e["created_at"],
                updated_at=e["updated_at"],
            )
            for e in entries
        ]

    def create_notebook(self, username: str, name: str) -> NotebookMeta:
        notebook_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        # Create directory tree
        nb_dir = self._notebook_dir(username, notebook_id)
        for sub in _NOTEBOOK_SUBDIRS:
            (nb_dir / sub).mkdir(parents=True, exist_ok=True)

        # Update index
        entries = self._read_index(username)
        entry = {
            "id": notebook_id,
            "name": name,
            "created_at": now,
            "updated_at": now,
        }
        entries.append(entry)
        self._write_index(username, entries)

        return NotebookMeta(**entry)

    def delete_notebook(self, username: str, notebook_id: str) -> None:
        entries = self._read_index(username)
        new_entries = [e for e in entries if e["id"] != notebook_id]
        if len(new_entries) == len(entries):
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} not found for user {username!r}"
            )

        # Remove directory
        nb_dir = self._notebook_dir(username, notebook_id)
        if nb_dir.exists():
            shutil.rmtree(nb_dir)

        self._write_index(username, new_entries)

    def rename_notebook(self, username: str, notebook_id: str, new_name: str) -> None:
        entries = self._read_index(username)
        found = False
        for e in entries:
            if e["id"] == notebook_id:
                e["name"] = new_name
                e["updated_at"] = datetime.now(timezone.utc).isoformat()
                found = True
                break
        if not found:
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} not found for user {username!r}"
            )
        self._write_index(username, entries)

    # ------------------------------------------------------------------
    # Uploads
    # ------------------------------------------------------------------

    def save_upload(self, username: str, notebook_id: str, filename: str, data: bytes) -> Path:
        path = self._safe_resolve(username, "notebooks", notebook_id, "uploads", filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def list_uploads(self, username: str, notebook_id: str) -> list[str]:
        uploads_dir = self._safe_resolve(username, "notebooks", notebook_id, "uploads")
        if not uploads_dir.exists():
            return []
        return [f.name for f in uploads_dir.iterdir() if f.is_file()]

    # ------------------------------------------------------------------
    # Sources (extracted text)
    # ------------------------------------------------------------------

    def save_source(self, username: str, notebook_id: str, source_name: str, text: str) -> Path:
        path = self._safe_resolve(username, "notebooks", notebook_id, "sources", source_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def list_sources(self, username: str, notebook_id: str) -> list[str]:
        sources_dir = self._safe_resolve(username, "notebooks", notebook_id, "sources")
        if not sources_dir.exists():
            return []
        return [f.name for f in sources_dir.iterdir() if f.is_file()]

    # ------------------------------------------------------------------
    # Chroma
    # ------------------------------------------------------------------

    def get_chroma_dir(self, username: str, notebook_id: str) -> Path:
        chroma_dir = self._safe_resolve(username, "notebooks", notebook_id, "chroma")
        chroma_dir.mkdir(parents=True, exist_ok=True)
        return chroma_dir

    # ------------------------------------------------------------------
    # Chat
    # ------------------------------------------------------------------

    def append_chat_message(self, username: str, notebook_id: str, message: dict) -> None:
        chat_dir = self._safe_resolve(username, "notebooks", notebook_id, "chat")
        chat_dir.mkdir(parents=True, exist_ok=True)
        messages_path = chat_dir / "messages.jsonl"
        with open(messages_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(message, ensure_ascii=False) + "\n")

    def load_chat_history(self, username: str, notebook_id: str) -> list[dict]:
        messages_path = self._safe_resolve(
            username, "notebooks", notebook_id, "chat", "messages.jsonl"
        )
        if not messages_path.exists():
            return []
        messages = []
        with open(messages_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    messages.append(json.loads(line))
        return messages

    # ------------------------------------------------------------------
    # Artifacts
    # ------------------------------------------------------------------

    def save_artifact(
        self, username: str, notebook_id: str, kind: str, filename: str, data: bytes | str
    ) -> Path:
        path = self._safe_resolve(
            username, "notebooks", notebook_id, "artifacts", kind, filename
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")
        return path

    def list_artifacts(self, username: str, notebook_id: str, kind: str) -> list[str]:
        artifacts_dir = self._safe_resolve(
            username, "notebooks", notebook_id, "artifacts", kind
        )
        if not artifacts_dir.exists():
            return []
        return [f.name for f in artifacts_dir.iterdir() if f.is_file()]

    def get_artifact_path(
        self, username: str, notebook_id: str, kind: str, filename: str
    ) -> Path:
        return self._safe_resolve(
            username, "notebooks", notebook_id, "artifacts", kind, filename
        )

    def read_artifact(
        self, username: str, notebook_id: str, kind: str, filename: str
    ) -> str | None:
        """Read and return the text content of an artifact, or None if missing."""
        path = self.get_artifact_path(username, notebook_id, kind, filename)
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8")
