"""
End-to-end workflow tests (spans specs 01-09).

These tests simulate complete user journeys through the application:
upload documents → chat with RAG → generate artifacts.

All external APIs (LLM, OpenAI TTS) are mocked. Internal layers (storage,
ingestion, ChromaDB) are real.
"""

import pytest


class TestUploadChatReportWorkflow:
    """Upload a file → chat about it → generate a report."""

    def test_upload_then_chat_then_report(
        self, storage, test_username, mock_embedding_model, mock_llm,
        mock_llm_report, sample_txt_bytes,
    ):
        from pipeline.ingestion import ingest_file
        from pipeline.chat import chat
        from pipeline.reports import generate_report

        # Step 1: Create a notebook
        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "E2E Test Notebook")

        # Step 2: Upload and ingest a file
        ingest_result = ingest_file(
            username=test_username,
            notebook_id=nb.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        assert ingest_result["status"] == "ok"

        # Step 3: Chat about the content
        chat_result = chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="What are the main topics covered?",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        assert "answer" in chat_result

        # Step 4: Generate a report
        report_result = generate_report(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_report,
        )
        assert report_result["status"] == "ok"

        # Step 5: Verify everything persisted
        uploads = storage.list_uploads(test_username, nb.id)
        assert "notes.txt" in uploads
        history = storage.load_chat_history(test_username, nb.id)
        assert len(history) >= 2
        reports = storage.list_artifacts(test_username, nb.id, "reports")
        assert len(reports) >= 1


class TestMultiSourceChat:
    """Upload multiple sources → chat should draw from all of them."""

    def test_multi_source_chat_with_citations(
        self, storage, test_username, mock_embedding_model, mock_llm,
        sample_txt_bytes,
    ):
        from pipeline.ingestion import ingest_file
        from pipeline.chat import chat

        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "Multi-Source NB")

        # Ingest two different files
        ingest_file(
            username=test_username, notebook_id=nb.id,
            filename="source_a.txt",
            file_bytes=b"Supervised learning uses labeled data for training models.",
            storage=storage, embedding_model=mock_embedding_model,
        )
        ingest_file(
            username=test_username, notebook_id=nb.id,
            filename="source_b.txt",
            file_bytes=b"Unsupervised learning finds patterns in unlabeled data.",
            storage=storage, embedding_model=mock_embedding_model,
        )

        # Chat
        result = chat(
            username=test_username,
            notebook_id=nb.id,
            user_message="Compare supervised and unsupervised learning",
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm,
        )
        assert "answer" in result
        # Both sources should be in the uploaded list
        uploads = storage.list_uploads(test_username, nb.id)
        assert "source_a.txt" in uploads
        assert "source_b.txt" in uploads


class TestFullArtifactSuite:
    """Generate all three artifact types from a single notebook."""

    def test_full_artifact_generation_suite(
        self, storage, test_username, mock_embedding_model,
        mock_llm_report, mock_llm_quiz, mock_llm_podcast,
        mock_tts, sample_txt_bytes,
    ):
        from pipeline.ingestion import ingest_file
        from pipeline.reports import generate_report
        from pipeline.quizzes import generate_quiz
        from pipeline.podcasts import generate_podcast

        storage.ensure_user_dir(test_username)
        nb = storage.create_notebook(test_username, "Artifact Suite NB")

        # Ingest
        ingest_file(
            username=test_username, notebook_id=nb.id,
            filename="content.txt", file_bytes=sample_txt_bytes,
            storage=storage, embedding_model=mock_embedding_model,
        )

        # Generate all artifacts
        report = generate_report(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_report,
        )
        quiz = generate_quiz(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_quiz,
        )
        podcast = generate_podcast(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_podcast,
        )

        assert report["status"] == "ok"
        assert quiz["status"] == "ok"
        assert podcast["status"] == "ok"

        # All artifacts should be listed
        assert len(storage.list_artifacts(test_username, nb.id, "reports")) >= 1
        assert len(storage.list_artifacts(test_username, nb.id, "quizzes")) >= 1
        assert len(storage.list_artifacts(test_username, nb.id, "podcasts")) >= 2  # .md + .mp3


class TestNotebookSwitching:
    """Switching notebooks loads the correct data."""

    def test_notebook_switch_loads_correct_data(
        self, storage, test_username, mock_embedding_model, mock_llm,
        sample_txt_bytes,
    ):
        from pipeline.ingestion import ingest_file
        from pipeline.chat import chat

        storage.ensure_user_dir(test_username)
        nb_a = storage.create_notebook(test_username, "Notebook A")
        nb_b = storage.create_notebook(test_username, "Notebook B")

        # Ingest into NB-A only
        ingest_file(
            username=test_username, notebook_id=nb_a.id,
            filename="a_content.txt", file_bytes=sample_txt_bytes,
            storage=storage, embedding_model=mock_embedding_model,
        )

        # Chat in NB-A
        chat(
            username=test_username, notebook_id=nb_a.id,
            user_message="Question for NB-A",
            storage=storage, embedding_model=mock_embedding_model, llm=mock_llm,
        )

        # Verify NB-A has data, NB-B is empty
        assert len(storage.list_uploads(test_username, nb_a.id)) > 0
        assert len(storage.list_uploads(test_username, nb_b.id)) == 0
        assert len(storage.load_chat_history(test_username, nb_a.id)) >= 2
        assert len(storage.load_chat_history(test_username, nb_b.id)) == 0
