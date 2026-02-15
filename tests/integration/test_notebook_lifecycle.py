"""
Integration tests for the full notebook lifecycle (spec 02).

Tests notebook creation, data population, isolation, and deletion
using the real storage service with a temporary directory.
"""

import pytest


class TestNotebookLifecycle:
    """Create → populate → verify isolation → delete (spec 02)."""

    def test_create_and_list_notebooks(self, storage, test_username):
        """Creating notebooks and listing them back."""
        storage.ensure_user_dir(test_username)
        nb1 = storage.create_notebook(test_username, "Notebook A")
        nb2 = storage.create_notebook(test_username, "Notebook B")

        notebooks = storage.list_notebooks(test_username)
        names = {n.name for n in notebooks}
        assert "Notebook A" in names
        assert "Notebook B" in names

    def test_notebook_isolation_chroma(self, storage, test_username):
        """Two notebooks have separate Chroma directories."""
        storage.ensure_user_dir(test_username)
        nb1 = storage.create_notebook(test_username, "NB1")
        nb2 = storage.create_notebook(test_username, "NB2")

        dir1 = storage.get_chroma_dir(test_username, nb1.id)
        dir2 = storage.get_chroma_dir(test_username, nb2.id)
        assert dir1 != dir2
        assert dir1.exists()
        assert dir2.exists()

    def test_notebook_isolation_chat(self, storage, test_username):
        """Chat messages in one notebook don't appear in another."""
        storage.ensure_user_dir(test_username)
        nb1 = storage.create_notebook(test_username, "NB1")
        nb2 = storage.create_notebook(test_username, "NB2")

        storage.append_chat_message(test_username, nb1.id, {
            "role": "user", "content": "Message in NB1",
            "timestamp": "2025-01-01T00:00:00Z",
        })

        history1 = storage.load_chat_history(test_username, nb1.id)
        history2 = storage.load_chat_history(test_username, nb2.id)
        assert len(history1) == 1
        assert len(history2) == 0

    def test_delete_notebook_cleans_all_data(self, storage, test_username):
        """Deleting a notebook removes uploads, sources, chat, artifacts, and chroma."""
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "To Delete")

        # Populate with data
        storage.save_upload(test_username, nb.id, "file.txt", b"data")
        storage.save_source(test_username, nb.id, "file.txt", "extracted text")
        storage.append_chat_message(test_username, nb.id, {
            "role": "user", "content": "hello", "timestamp": "2025-01-01T00:00:00Z",
        })
        storage.save_artifact(test_username, nb.id, "reports", "r.md", "report")

        chroma_dir = storage.get_chroma_dir(test_username, nb.id)
        nb_dir = chroma_dir.parent.parent

        # Delete
        storage.delete_notebook(test_username, nb.id)

        assert not nb_dir.exists()
        assert len(storage.list_notebooks(test_username)) == 0
