"""
Unit tests for storage custom exceptions (spec 03).
"""

import pytest


class TestStorageExceptions:
    """Verify the exception hierarchy is correct."""

    def test_storage_error_is_base(self):
        from storage.exceptions import StorageError
        assert issubclass(StorageError, Exception)

    def test_notebook_not_found_error_inherits(self):
        from storage.exceptions import NotebookNotFoundError, StorageError
        assert issubclass(NotebookNotFoundError, StorageError)
        err = NotebookNotFoundError("missing")
        assert isinstance(err, StorageError)

    def test_path_traversal_error_inherits(self):
        from storage.exceptions import PathTraversalError, StorageError
        assert issubclass(PathTraversalError, StorageError)
        err = PathTraversalError("bad path")
        assert isinstance(err, StorageError)
