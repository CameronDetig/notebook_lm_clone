"""
Integration tests for quiz artifact generation (spec 07).

Uses real filesystem + ChromaDB. LLM is mocked.
"""

import pytest


class TestQuizGeneration:
    """Generate quiz artifacts from notebook sources (spec 07)."""

    def test_generate_quiz_creates_md_file(
        self, storage, test_username, mock_embedding_model, mock_llm_quiz,
        notebook_with_sources,
    ):
        from pipeline.quizzes import generate_quiz

        nb, _ = notebook_with_sources
        result = generate_quiz(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_quiz,
        )
        assert result["status"] == "ok"
        assert result["filename"].endswith(".md")

        artifacts = storage.list_artifacts(test_username, nb.id, "quizzes")
        assert result["filename"] in artifacts

    def test_quiz_has_mc_section(
        self, storage, test_username, mock_embedding_model, mock_llm_quiz,
        notebook_with_sources,
    ):
        """The quiz should contain a Multiple Choice section."""
        from pipeline.quizzes import generate_quiz

        nb, _ = notebook_with_sources
        result = generate_quiz(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_quiz,
        )
        path = storage.get_artifact_path(
            test_username, nb.id, "quizzes", result["filename"]
        )
        content = path.read_text()
        assert "Multiple Choice" in content

    def test_quiz_has_short_answer_section(
        self, storage, test_username, mock_embedding_model, mock_llm_quiz,
        notebook_with_sources,
    ):
        """The quiz should contain a Short Answer section."""
        from pipeline.quizzes import generate_quiz

        nb, _ = notebook_with_sources
        result = generate_quiz(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_quiz,
        )
        path = storage.get_artifact_path(
            test_username, nb.id, "quizzes", result["filename"]
        )
        content = path.read_text()
        assert "Short Answer" in content

    def test_quiz_has_answer_key(
        self, storage, test_username, mock_embedding_model, mock_llm_quiz,
        notebook_with_sources,
    ):
        """The quiz should contain an Answer Key section."""
        from pipeline.quizzes import generate_quiz

        nb, _ = notebook_with_sources
        result = generate_quiz(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_quiz,
        )
        path = storage.get_artifact_path(
            test_username, nb.id, "quizzes", result["filename"]
        )
        content = path.read_text()
        assert "Answer Key" in content

    def test_quiz_no_sources_returns_error(
        self, storage, test_username, test_notebook, mock_embedding_model, mock_llm_quiz,
    ):
        """Generating a quiz with no sources should return an error."""
        from pipeline.quizzes import generate_quiz

        result = generate_quiz(
            username=test_username,
            notebook_id=test_notebook.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_quiz,
        )
        assert result["status"] == "error"
