"""
Root conftest.py — shared fixtures for all test categories.

Provides:
- Temporary base directory (replaces /data/users)
- StorageService instance backed by tmp dir
- Mock LLM (ChatGroq)
- Mock embedding model (SentenceTransformer)
- Sample file bytes from tests/fixtures/
- Convenience helpers (test_username, pre-created notebook)
"""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Path to the fixtures directory
FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Basic identity fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def test_username():
    """A stable username used across tests."""
    return "testuser"


@pytest.fixture(scope="session")
def other_username():
    """A second username for isolation tests."""
    return "otheruser"


# ---------------------------------------------------------------------------
# Filesystem fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_base_dir(tmp_path):
    """
    Temporary directory that acts as the storage base (replaces /data/users).
    Unique per test function.
    """
    return tmp_path


@pytest.fixture
def storage(tmp_base_dir):
    """
    StorageService instance backed by a temporary directory.
    Will fail until StorageService is implemented — that's intentional.
    """
    from storage.service import StorageService
    return StorageService(base_dir=str(tmp_base_dir))


@pytest.fixture
def test_notebook(storage, test_username):
    """
    Create a notebook for the test user and return its metadata.
    Depends on storage.create_notebook() being implemented.
    """
    storage.ensure_user_dir(test_username)
    return storage.create_notebook(test_username, "Test Notebook")


# ---------------------------------------------------------------------------
# Sample file fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sample_txt_bytes():
    """Raw bytes of the sample TXT fixture."""
    return (FIXTURES_DIR / "sample.txt").read_bytes()


@pytest.fixture(scope="session")
def sample_pdf_bytes():
    """
    Raw bytes of the sample PDF fixture.
    Run `python tests/generate_fixtures.py` first to create it.
    """
    pdf_path = FIXTURES_DIR / "sample.pdf"
    if not pdf_path.exists():
        pytest.skip("sample.pdf not generated — run: python tests/generate_fixtures.py")
    return pdf_path.read_bytes()


@pytest.fixture(scope="session")
def sample_pptx_bytes():
    """
    Raw bytes of the sample PPTX fixture.
    Run `python tests/generate_fixtures.py` first to create it.
    """
    pptx_path = FIXTURES_DIR / "sample.pptx"
    if not pptx_path.exists():
        pytest.skip("sample.pptx not generated — run: python tests/generate_fixtures.py")
    return pptx_path.read_bytes()


# ---------------------------------------------------------------------------
# Mock LLM
# ---------------------------------------------------------------------------

def _make_mock_llm_response(content):
    """Helper: create a mock LLM message object with .content attribute."""
    msg = MagicMock()
    msg.content = content
    return msg


@pytest.fixture
def mock_llm():
    """
    A MagicMock standing in for ChatGroq.
    By default returns a simple answer with a CITATIONS line.
    Override mock_llm.invoke.return_value in individual tests as needed.
    """
    llm = MagicMock()
    default_response = (
        "This is the answer. [Source: sample.txt, full document]\n\n"
        'CITATIONS: [{"source_name": "sample.txt", "source_type": "txt", '
        '"loc": "full document", "snippet": "sample text content"}]'
    )
    llm.invoke.return_value = _make_mock_llm_response(default_response)
    return llm


@pytest.fixture
def mock_llm_report():
    """Mock LLM that returns a structured report."""
    llm = MagicMock()
    report_content = (
        "# Report: Test Notebook\n\n"
        "## Overview\nThis is a test report.\n\n"
        "## Key Concepts\n\n"
        "### Concept A\nDescription of concept A. "
        "[Source: sample.txt, full document]\n\n"
        "## Conclusion\nSummary here.\n"
    )
    llm.invoke.return_value = _make_mock_llm_response(report_content)
    return llm


@pytest.fixture
def mock_llm_quiz():
    """Mock LLM that returns a quiz with MC + short answer + answer key."""
    llm = MagicMock()
    quiz_content = (
        "# Quiz: Test Notebook\n\n"
        "## Multiple Choice\n\n"
        "**1.** What is the main topic?\n"
        "- A) Option one\n- B) Option two\n"
        "- C) Option three\n- D) Option four\n\n"
        "## Short Answer\n\n"
        "**1.** Explain the concept.\n\n"
        "## Answer Key\n\n"
        "### Multiple Choice\n"
        "1. **B** — Explanation. [Source: sample.txt, full document]\n\n"
        "### Short Answer\n"
        "1. Expected answer. [Source: sample.txt, full document]\n"
    )
    llm.invoke.return_value = _make_mock_llm_response(quiz_content)
    return llm


@pytest.fixture
def mock_llm_podcast():
    """Mock LLM that returns a podcast script."""
    llm = MagicMock()
    script_content = (
        "# Podcast: Test Notebook\n\n"
        "Welcome to today's episode where we dive into the fascinating "
        "world of testing.\n\n"
        "One of the most important aspects is making sure your code "
        "works correctly.\n\n"
        "Thanks for listening!"
    )
    llm.invoke.return_value = _make_mock_llm_response(script_content)
    return llm


# ---------------------------------------------------------------------------
# Mock embedding model
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_embedding_model():
    """
    A MagicMock standing in for SentenceTransformer.
    Returns 384-dimensional zero vectors (matching all-MiniLM-L6-v2 output dim).
    """
    model = MagicMock()
    model.encode.return_value = [[0.0] * 384]  # single embedding
    # Support batch calls: return one vector per input
    model.encode.side_effect = lambda texts, **kwargs: [[0.0] * 384 for _ in texts]
    return model


# ---------------------------------------------------------------------------
# Mock OpenAI TTS
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_tts(monkeypatch):
    """
    Patch requests.post to simulate OpenAI TTS API.
    Returns fake MP3 bytes.
    """
    fake_mp3 = b"\xff\xfb\x90\x00" + b"\x00" * 1024  # minimal MP3-like header

    mock_response = MagicMock()
    mock_response.ok = True
    mock_response.status_code = 200
    mock_response.text = ""
    mock_response.content = fake_mp3

    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")

    import requests
    monkeypatch.setattr(requests, "post", MagicMock(return_value=mock_response))
    return mock_response


@pytest.fixture
def mock_tts_failure(monkeypatch):
    """
    Patch requests.post to simulate OpenAI TTS API failure.
    """
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")

    mock_response = MagicMock()
    mock_response.ok = False
    mock_response.status_code = 429
    mock_response.text = "Rate limit exceeded"
    mock_response.content = b""

    import requests
    monkeypatch.setattr(requests, "post", MagicMock(return_value=mock_response))
    return mock_response
