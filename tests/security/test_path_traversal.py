"""
Security tests for path traversal protection (spec 03).

The storage service MUST prevent any path component from escaping the
base directory. These tests verify that malicious inputs are rejected.
"""

import pytest


class TestPathTraversal:
    """Attempting path traversal should raise PathTraversalError."""

    def test_traversal_in_username(self, storage):
        """Username containing ../ should be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.ensure_user_dir("../../../etc")

    def test_traversal_in_notebook_id(self, storage, test_username):
        """Notebook ID containing ../ should be rejected."""
        from storage.exceptions import PathTraversalError

        storage.ensure_user_dir(test_username)
        with pytest.raises(PathTraversalError):
            storage.get_chroma_dir(test_username, "../../other_user/notebooks/nb1")

    def test_traversal_in_filename(self, storage, test_username, test_notebook):
        """Upload filename containing ../ should be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.save_upload(
                test_username, test_notebook.id,
                "../../../etc/passwd", b"malicious"
            )

    def test_traversal_in_artifact_kind(self, storage, test_username, test_notebook):
        """Artifact kind containing ../ should be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.save_artifact(
                test_username, test_notebook.id,
                "../../../etc", "evil.md", "malicious content"
            )

    def test_traversal_double_encoded(self, storage, test_username):
        """Double-encoded traversal (..%2F) should also be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.ensure_user_dir("..%2F..%2Fetc")

    def test_traversal_in_source_name(self, storage, test_username, test_notebook):
        """Source name with traversal should be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.save_source(
                test_username, test_notebook.id,
                "../../secret.txt", "stolen data"
            )

    def test_traversal_absolute_path_username(self, storage):
        """Absolute path as username should be rejected."""
        from storage.exceptions import PathTraversalError

        with pytest.raises(PathTraversalError):
            storage.ensure_user_dir("/etc/passwd")
