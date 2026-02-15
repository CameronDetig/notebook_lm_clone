"""
End-to-end test fixtures.

E2E tests simulate complete user workflows: upload → ingest → chat → artifacts.
All external APIs are mocked, but internal layers are real.
"""

import pytest


def pytest_collection_modifyitems(items):
    """Auto-mark all tests in this directory as e2e tests."""
    for item in items:
        if "/e2e/" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
