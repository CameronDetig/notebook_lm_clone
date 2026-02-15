"""
Security test fixtures.

These tests verify path traversal protection and user isolation.
"""

import pytest


def pytest_collection_modifyitems(items):
    """Auto-mark all tests in this directory as security tests."""
    for item in items:
        if "/security/" in str(item.fspath):
            item.add_marker(pytest.mark.security)
