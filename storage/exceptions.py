"""Custom exceptions for the storage service."""


class StorageError(Exception):
    """Base exception for all storage-related errors."""


class NotebookNotFoundError(StorageError):
    """Raised when a notebook ID does not exist for the given user."""


class PathTraversalError(StorageError):
    """Raised when a resolved path escapes the base directory."""
