"""
Integration tests for podcast artifact generation (spec 08).

Uses real filesystem + ChromaDB. LLM and ElevenLabs TTS are mocked.
"""

import pytest


class TestPodcastGeneration:
    """Generate podcast script + audio from notebook sources (spec 08)."""

    def test_generate_podcast_creates_md_and_mp3(
        self, storage, test_username, mock_embedding_model, mock_llm_podcast,
        mock_tts, notebook_with_sources,
    ):
        from pipeline.podcasts import generate_podcast

        nb, _ = notebook_with_sources
        result = generate_podcast(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_podcast,
        )
        assert result["status"] == "ok"
        assert result["script_filename"].endswith(".md")
        assert result["audio_filename"].endswith(".mp3")

        artifacts = storage.list_artifacts(test_username, nb.id, "podcasts")
        assert result["script_filename"] in artifacts
        assert result["audio_filename"] in artifacts

    def test_podcast_script_saved_on_tts_failure(
        self, storage, test_username, mock_embedding_model, mock_llm_podcast,
        mock_tts_failure, notebook_with_sources,
    ):
        """If ElevenLabs fails, the script .md should still be saved."""
        from pipeline.podcasts import generate_podcast

        nb, _ = notebook_with_sources
        result = generate_podcast(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_podcast,
        )
        # Script should exist even though audio failed
        assert result["script_filename"] is not None
        artifacts = storage.list_artifacts(test_username, nb.id, "podcasts")
        assert result["script_filename"] in artifacts

    def test_podcast_partial_status_on_tts_error(
        self, storage, test_username, mock_embedding_model, mock_llm_podcast,
        mock_tts_failure, notebook_with_sources,
    ):
        """TTS failure should result in partial status, not a crash."""
        from pipeline.podcasts import generate_podcast

        nb, _ = notebook_with_sources
        result = generate_podcast(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_podcast,
        )
        assert result["status"] == "partial"
        assert result.get("audio_filename") is None or "error" in result.get("message", "").lower()

    def test_podcast_no_sources_returns_error(
        self, storage, test_username, test_notebook, mock_embedding_model, mock_llm_podcast,
    ):
        """Generating a podcast with no sources should return an error."""
        from pipeline.podcasts import generate_podcast

        result = generate_podcast(
            username=test_username,
            notebook_id=test_notebook.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_podcast,
        )
        assert result["status"] == "error"

    def test_multiple_podcasts_coexist(
        self, storage, test_username, mock_embedding_model, mock_llm_podcast,
        mock_tts, notebook_with_sources,
    ):
        """Multiple podcasts in the same notebook should all persist."""
        from pipeline.podcasts import generate_podcast

        nb, _ = notebook_with_sources
        p1 = generate_podcast(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_podcast,
        )
        p2 = generate_podcast(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_podcast,
        )
        artifacts = storage.list_artifacts(test_username, nb.id, "podcasts")
        assert p1["script_filename"] in artifacts
        assert p2["script_filename"] in artifacts
        assert p1["script_filename"] != p2["script_filename"]
