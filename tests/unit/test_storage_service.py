"""
Unit tests for the StorageService class (spec 03).

Tests cover every public method using a tmp directory as the base.
No external services required — pure filesystem operations.
"""

import json

import pytest


# ---------------------------------------------------------------------------
# User directory
# ---------------------------------------------------------------------------

class TestEnsureUserDir:
    """StorageService.ensure_user_dir (spec 03)"""

    def test_creates_directory(self, storage, test_username):
        """First call creates /base/<username>/notebooks/."""
        path = storage.ensure_user_dir(test_username)
        assert path.exists()
        assert (path / "notebooks").is_dir()

    def test_idempotent(self, storage, test_username):
        """Calling twice doesn't raise or lose data."""
        path1 = storage.ensure_user_dir(test_username)
        path2 = storage.ensure_user_dir(test_username)
        assert path1 == path2
        assert path1.exists()


# ---------------------------------------------------------------------------
# Notebook CRUD
# ---------------------------------------------------------------------------

class TestNotebookCRUD:
    """StorageService notebook create/list/delete/rename (specs 02-03)"""

    def test_list_notebooks_empty(self, storage, test_username):
        """New user has no notebooks."""
        storage.ensure_user_dir(test_username)
        notebooks = storage.list_notebooks(test_username)
        assert notebooks == []

    def test_create_notebook_returns_metadata(self, storage, test_username):
        """create_notebook returns an object with id, name, created_at, updated_at."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "My Notebook")
        assert nb.id
        assert nb.name == "My Notebook"
        assert nb.created_at
        assert nb.updated_at

    def test_create_notebook_creates_directory_tree(self, storage, test_username):
        """All subdirectories exist after creation."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "My Notebook")
        nb_dir = storage.get_chroma_dir(test_username, nb.id).parent.parent
        for subdir in ["uploads", "sources", "chroma", "chat",
                        "artifacts/reports", "artifacts/quizzes", "artifacts/podcasts"]:
            assert (nb_dir / subdir).is_dir(), f"Missing: {subdir}"

    def test_create_notebook_writes_index_json(self, storage, test_username):
        """index.json contains the new notebook after creation."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "My Notebook")
        notebooks = storage.list_notebooks(test_username)
        assert len(notebooks) == 1
        assert notebooks[0].id == nb.id

    def test_list_notebooks_after_create(self, storage, test_username):
        """Multiple notebooks are all listed."""
        storage.ensure_user_dir(test_username)
        nb1 = storage.create_notebook(test_username, "First")
        nb2 = storage.create_notebook(test_username, "Second")
        notebooks = storage.list_notebooks(test_username)
        ids = {n.id for n in notebooks}
        assert nb1.id in ids
        assert nb2.id in ids

    def test_delete_notebook_removes_directory(self, storage, test_username):
        """Deleting a notebook removes its directory tree."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "To Delete")
        chroma_dir = storage.get_chroma_dir(test_username, nb.id)
        assert chroma_dir.parent.parent.exists()

        storage.delete_notebook(test_username, nb.id)
        assert not chroma_dir.parent.parent.exists()

    def test_delete_notebook_removes_from_index(self, storage, test_username):
        """Deleted notebook no longer appears in list."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "To Delete")
        storage.delete_notebook(test_username, nb.id)
        notebooks = storage.list_notebooks(test_username)
        assert all(n.id != nb.id for n in notebooks)

    def test_delete_notebook_nonexistent_raises(self, storage, test_username):
        """Deleting a non-existent notebook raises NotebookNotFoundError."""
        from storage.exceptions import NotebookNotFoundError
        storage.ensure_user_dir(test_username)
        with pytest.raises(NotebookNotFoundError):
            storage.delete_notebook(test_username, "nonexistent-id")

    def test_rename_notebook_updates_index(self, storage, test_username):
        """Renaming changes the name in the notebook list."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "Old Name")
        storage.rename_notebook(test_username, nb.id, "New Name")
        notebooks = storage.list_notebooks(test_username)
        renamed = [n for n in notebooks if n.id == nb.id][0]
        assert renamed.name == "New Name"

    def test_rename_notebook_no_filesystem_move(self, storage, test_username):
        """Renaming doesn't change the directory (it uses UUID, not name)."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "Old Name")
        chroma_before = storage.get_chroma_dir(test_username, nb.id)
        storage.rename_notebook(test_username, nb.id, "New Name")
        chroma_after = storage.get_chroma_dir(test_username, nb.id)
        assert chroma_before == chroma_after

    def test_notebook_ids_are_uuids(self, storage, test_username):
        """Notebook IDs should be valid UUID4 strings."""
        import uuid
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "Test")
        uuid.UUID(nb.id, version=4)  # Raises ValueError if invalid


# ---------------------------------------------------------------------------
# Uploads
# ---------------------------------------------------------------------------

class TestUploads:
    """StorageService upload methods (spec 03)"""

    def test_save_upload_writes_file(self, storage, test_username, test_notebook):
        path = storage.save_upload(
            test_username, test_notebook.id, "doc.txt", b"hello world"
        )
        assert path.exists()
        assert path.read_bytes() == b"hello world"

    def test_list_uploads(self, storage, test_username, test_notebook):
        storage.save_upload(test_username, test_notebook.id, "a.txt", b"aaa")
        storage.save_upload(test_username, test_notebook.id, "b.txt", b"bbb")
        uploads = storage.list_uploads(test_username, test_notebook.id)
        assert "a.txt" in uploads
        assert "b.txt" in uploads


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

class TestSources:
    """StorageService source (extracted text) methods (spec 03)"""

    def test_save_source_writes_text(self, storage, test_username, test_notebook):
        path = storage.save_source(
            test_username, test_notebook.id, "doc.txt", "extracted text here"
        )
        assert path.exists()
        assert path.read_text() == "extracted text here"

    def test_list_sources(self, storage, test_username, test_notebook):
        storage.save_source(test_username, test_notebook.id, "a.txt", "aaa")
        storage.save_source(test_username, test_notebook.id, "b.txt", "bbb")
        sources = storage.list_sources(test_username, test_notebook.id)
        assert "a.txt" in sources
        assert "b.txt" in sources


# ---------------------------------------------------------------------------
# Chroma directory
# ---------------------------------------------------------------------------

class TestChromaDir:
    """StorageService.get_chroma_dir (spec 03)"""

    def test_returns_path_and_creates_if_needed(self, storage, test_username, test_notebook):
        chroma_dir = storage.get_chroma_dir(test_username, test_notebook.id)
        assert chroma_dir.exists()
        assert chroma_dir.is_dir()


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class TestChat:
    """StorageService chat persistence methods (spec 03)"""

    def test_append_chat_message_creates_jsonl(self, storage, test_username, test_notebook):
        msg = {"role": "user", "content": "Hello", "timestamp": "2025-01-01T00:00:00Z"}
        storage.append_chat_message(test_username, test_notebook.id, msg)
        history = storage.load_chat_history(test_username, test_notebook.id)
        assert len(history) == 1
        assert history[0]["content"] == "Hello"

    def test_append_chat_message_appends(self, storage, test_username, test_notebook):
        msg1 = {"role": "user", "content": "First", "timestamp": "2025-01-01T00:00:00Z"}
        msg2 = {"role": "assistant", "content": "Second", "citations": [], "timestamp": "2025-01-01T00:00:01Z"}
        storage.append_chat_message(test_username, test_notebook.id, msg1)
        storage.append_chat_message(test_username, test_notebook.id, msg2)
        history = storage.load_chat_history(test_username, test_notebook.id)
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_load_chat_history_empty(self, storage, test_username, test_notebook):
        history = storage.load_chat_history(test_username, test_notebook.id)
        assert history == []


# ---------------------------------------------------------------------------
# Artifacts
# ---------------------------------------------------------------------------

class TestArtifacts:
    """StorageService artifact methods (spec 03)"""

    @pytest.mark.parametrize("kind", ["reports", "quizzes", "podcasts"])
    def test_save_artifact_md(self, storage, test_username, test_notebook, kind):
        content = f"# {kind.title()} Content"
        path = storage.save_artifact(
            test_username, test_notebook.id, kind, "test.md", content
        )
        assert path.exists()
        assert path.read_text() == content

    def test_save_artifact_podcasts_mp3(self, storage, test_username, test_notebook):
        audio_bytes = b"\xff\xfb\x90\x00" + b"\x00" * 100
        path = storage.save_artifact(
            test_username, test_notebook.id, "podcasts", "test.mp3", audio_bytes
        )
        assert path.exists()
        assert path.read_bytes() == audio_bytes

    def test_list_artifacts(self, storage, test_username, test_notebook):
        storage.save_artifact(
            test_username, test_notebook.id, "reports", "r1.md", "report 1"
        )
        storage.save_artifact(
            test_username, test_notebook.id, "reports", "r2.md", "report 2"
        )
        artifacts = storage.list_artifacts(test_username, test_notebook.id, "reports")
        assert "r1.md" in artifacts
        assert "r2.md" in artifacts

    def test_get_artifact_path(self, storage, test_username, test_notebook):
        storage.save_artifact(
            test_username, test_notebook.id, "quizzes", "q1.md", "quiz"
        )
        path = storage.get_artifact_path(
            test_username, test_notebook.id, "quizzes", "q1.md"
        )
        assert path.exists()
