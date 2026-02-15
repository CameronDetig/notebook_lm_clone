"""
Security tests for user data isolation (specs 01-03).

One user must NEVER be able to access another user's notebooks, chat
history, uploads, or artifacts through the storage service.
"""

import pytest


class TestUserIsolation:
    """Verify that user A cannot access user B's data."""

    def test_user_cannot_list_other_notebooks(self, storage, test_username, other_username):
        """User A's notebook list doesn't include user B's notebooks."""
        storage.ensure_user_dir(test_username)
        storage.ensure_user_dir(other_username)

        storage.create_notebook(test_username, "A's Notebook")
        storage.create_notebook(other_username, "B's Notebook")

        a_notebooks = storage.list_notebooks(test_username)
        b_notebooks = storage.list_notebooks(other_username)

        a_names = {n.name for n in a_notebooks}
        b_names = {n.name for n in b_notebooks}

        assert "A's Notebook" in a_names
        assert "B's Notebook" not in a_names
        assert "B's Notebook" in b_names
        assert "A's Notebook" not in b_names

    def test_user_cannot_read_other_chat(self, storage, test_username, other_username):
        """User A's chat history is not visible to user B."""
        storage.ensure_user_dir(test_username)
        storage.ensure_user_dir(other_username)

        nb_a = storage.create_notebook(test_username, "A's NB")
        nb_b = storage.create_notebook(other_username, "B's NB")

        storage.append_chat_message(test_username, nb_a.id, {
            "role": "user", "content": "Secret message from A",
            "timestamp": "2025-01-01T00:00:00Z",
        })

        # User B's notebook should have no chat
        history_b = storage.load_chat_history(other_username, nb_b.id)
        assert len(history_b) == 0

        # User B cannot load user A's chat by using A's notebook ID
        # (The storage service resolves paths per-user, so this should
        # either return empty or raise an error)
        from storage.exceptions import NotebookNotFoundError
        try:
            history_cross = storage.load_chat_history(other_username, nb_a.id)
            # If it doesn't raise, it should return empty (NB doesn't exist for B)
            assert len(history_cross) == 0
        except NotebookNotFoundError:
            pass  # This is also acceptable

    def test_user_cannot_access_other_artifacts(self, storage, test_username, other_username):
        """Artifacts saved by user A are not listed for user B."""
        storage.ensure_user_dir(test_username)
        storage.ensure_user_dir(other_username)

        nb_a = storage.create_notebook(test_username, "A's NB")
        nb_b = storage.create_notebook(other_username, "B's NB")

        storage.save_artifact(test_username, nb_a.id, "reports", "secret.md", "A's report")

        # User B should not see A's artifacts
        b_artifacts = storage.list_artifacts(other_username, nb_b.id, "reports")
        assert "secret.md" not in b_artifacts

    def test_user_cannot_access_other_uploads(self, storage, test_username, other_username):
        """Uploads by user A are not visible to user B."""
        storage.ensure_user_dir(test_username)
        storage.ensure_user_dir(other_username)

        nb_a = storage.create_notebook(test_username, "A's NB")
        nb_b = storage.create_notebook(other_username, "B's NB")

        storage.save_upload(test_username, nb_a.id, "private.pdf", b"secret data")

        # User B should not see A's uploads
        b_uploads = storage.list_uploads(other_username, nb_b.id)
        assert "private.pdf" not in b_uploads
