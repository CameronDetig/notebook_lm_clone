"""
Integration tests for the ingestion pipeline (spec 04).

Uses real filesystem + real text splitter + ChromaDB.
Embedding model is mocked (to avoid downloading the real model in CI).
URL fetching is mocked.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestIngestPDF:
    """PDF ingestion end-to-end (spec 04)."""

    def test_ingest_pdf_end_to_end(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_pdf_bytes
    ):
        from pipeline.ingestion import ingest_file

        result = ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="lecture.pdf",
            file_bytes=sample_pdf_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        assert result["status"] == "ok"
        assert result["source_name"] == "lecture.pdf"
        assert result["num_chunks"] > 0


class TestIngestPPTX:
    """PPTX ingestion end-to-end (spec 04)."""

    def test_ingest_pptx_end_to_end(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_pptx_bytes
    ):
        from pipeline.ingestion import ingest_file

        result = ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="slides.pptx",
            file_bytes=sample_pptx_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        assert result["status"] == "ok"
        assert result["source_name"] == "slides.pptx"
        assert result["num_chunks"] > 0


class TestIngestTXT:
    """TXT ingestion end-to-end (spec 04)."""

    def test_ingest_txt_end_to_end(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_txt_bytes
    ):
        from pipeline.ingestion import ingest_file

        result = ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        assert result["status"] == "ok"
        assert result["num_chunks"] > 0


class TestIngestURL:
    """URL ingestion end-to-end (spec 04)."""

    @patch("pipeline.ingestion.requests.get")
    def test_ingest_url_end_to_end(
        self, mock_get, storage, test_username, test_notebook, mock_embedding_model
    ):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><body><p>Machine learning overview content.</p></body></html>"
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        from pipeline.ingestion import ingest_url

        result = ingest_url(
            username=test_username,
            notebook_id=test_notebook.id,
            url="https://example.com/ml-overview",
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        assert result["status"] == "ok"
        assert result["num_chunks"] > 0


class TestChunkMetadata:
    """Verify chunk metadata is correct after ingestion (spec 04)."""

    def test_chunks_have_correct_metadata(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_txt_bytes
    ):
        from pipeline.ingestion import ingest_file
        import chromadb

        ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )

        chroma_dir = storage.get_chroma_dir(test_username, test_notebook.id)
        client = chromadb.PersistentClient(path=str(chroma_dir))
        collection = client.get_collection("sources")
        results = collection.get(include=["metadatas"])

        assert len(results["metadatas"]) > 0
        for meta in results["metadatas"]:
            assert "source_name" in meta
            assert "source_type" in meta
            assert "loc" in meta


class TestFileStorage:
    """Verify files are saved correctly during ingestion (spec 04)."""

    def test_raw_file_saved_in_uploads(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_txt_bytes
    ):
        from pipeline.ingestion import ingest_file

        ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        uploads = storage.list_uploads(test_username, test_notebook.id)
        assert "notes.txt" in uploads

    def test_extracted_text_saved_in_sources(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_txt_bytes
    ):
        from pipeline.ingestion import ingest_file

        ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        sources = storage.list_sources(test_username, test_notebook.id)
        assert len(sources) > 0


class TestDeduplication:
    """Re-ingesting the same file should not create duplicates (spec 04)."""

    def test_reingest_same_file_no_duplicates(
        self, storage, test_username, test_notebook, mock_embedding_model, sample_txt_bytes
    ):
        from pipeline.ingestion import ingest_file
        import chromadb

        # Ingest twice
        ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )
        result2 = ingest_file(
            username=test_username,
            notebook_id=test_notebook.id,
            filename="notes.txt",
            file_bytes=sample_txt_bytes,
            storage=storage,
            embedding_model=mock_embedding_model,
        )

        chroma_dir = storage.get_chroma_dir(test_username, test_notebook.id)
        client = chromadb.PersistentClient(path=str(chroma_dir))
        collection = client.get_collection("sources")
        all_docs = collection.get()

        # Count chunks for this source — should match single ingestion count
        assert len(all_docs["ids"]) == result2["num_chunks"]
