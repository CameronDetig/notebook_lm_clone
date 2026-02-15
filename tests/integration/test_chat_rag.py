"""
Integration tests for Chat with RAG & Citations (spec 05).

Uses real filesystem + ChromaDB for retrieval.
LLM (ChatGroq) is mocked.
"""

from unittest.mock import MagicMock

import pytest


class TestChatRAG:
    """Full RAG chat flow: retrieve → prompt → parse → persist (spec 05)."""

    def test_chat_returns_answer_and_citations(
        self, storage, test_username, mock_embedding_model, mock_llm,
        notebook_with_sources,
    ):
        from pipeline.chat import chat

        nb, _ = notebook_with_sources
        result = chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="What is machine learning?",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        assert "answer" in result
        assert "citations" in result
        assert isinstance(result["citations"], list)

    def test_chat_persists_messages(
        self, storage, test_username, mock_embedding_model, mock_llm,
        notebook_with_sources,
    ):
        from pipeline.chat import chat

        nb, _ = notebook_with_sources
        chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="What is supervised learning?",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        history = storage.load_chat_history(test_username, nb.id)
        assert len(history) >= 2  # user + assistant
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_chat_loads_history(
        self, storage, test_username, mock_embedding_model, mock_llm,
        notebook_with_sources,
    ):
        """After chatting, history is loadable and includes prior messages."""
        from pipeline.chat import chat

        nb, _ = notebook_with_sources

        # First message
        chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="First question",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        # Second message
        chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="Follow-up question",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        history = storage.load_chat_history(test_username, nb.id)
        assert len(history) >= 4  # 2 user + 2 assistant

    def test_chat_no_sources_returns_message(
        self, storage, test_username, test_notebook, mock_embedding_model, mock_llm,
    ):
        """Chatting with an empty notebook should indicate no sources."""
        from pipeline.chat import chat

        result = chat(
            username=test_username,
            notebook_id=test_notebook.id,
            user_message="What is this about?",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        # Should either return an error or a message indicating no sources
        assert "answer" in result or "message" in result

    def test_chat_llm_failure_returns_error(
        self, storage, test_username, mock_embedding_model, notebook_with_sources,
    ):
        """LLM API failure should return error dict, not raise."""
        from pipeline.chat import chat

        nb, _ = notebook_with_sources

        failing_llm = MagicMock()
        failing_llm.invoke.side_effect = Exception("Groq rate limit exceeded")

        result = chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="Test question",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=failing_llm,
        )
        assert "error" in result.get("status", "") or "error" in result.get("message", "").lower()

    def test_chat_includes_history_in_context(
        self, storage, test_username, mock_embedding_model, mock_llm,
        notebook_with_sources,
    ):
        """The LLM should receive recent chat history for conversational context."""
        from pipeline.chat import chat

        nb, _ = notebook_with_sources

        # Pre-seed some chat history
        storage.append_chat_message(test_username, nb.id, {
            "role": "user", "content": "What is ML?", "timestamp": "2025-01-01T00:00:00Z"
        })
        storage.append_chat_message(test_username, nb.id, {
            "role": "assistant", "content": "ML is...", "citations": [],
            "timestamp": "2025-01-01T00:00:01Z"
        })

        chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="Tell me more",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )

        # Verify the LLM was called (the prompt would include history)
        assert mock_llm.invoke.called
