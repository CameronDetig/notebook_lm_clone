"""
Integration test fixtures.

Uses real filesystem + real ChromaDB, but mocks external APIs (LLM, OpenAI TTS).
"""

import pytest


def pytest_collection_modifyitems(items):
    """Auto-mark all tests in this directory as integration tests."""
    for item in items:
        if "/integration/" in str(item.fspath):
            item.add_marker(pytest.mark.integration)


@pytest.fixture
def notebook_with_sources(storage, test_username, test_notebook, mock_embedding_model):
    """
    A notebook that already has ingested sources (TXT file).
    Useful for tests that need pre-existing data in ChromaDB.
    """
    from pipeline.ingestion import ingest_file

    sample_text = (
        "Machine learning is a subset of artificial intelligence. "
        "Supervised learning uses labeled data. "
        "Overfitting occurs when a model learns noise."
    )
    result = ingest_file(
        username=test_username,
        notebook_id=test_notebook.id,
        filename="ml_notes.txt",
        file_bytes=sample_text.encode("utf-8"),
        storage=storage,
        embedding_model=mock_embedding_model,
    )
    return test_notebook, result
