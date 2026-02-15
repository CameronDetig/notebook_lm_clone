"""
Integration tests for report artifact generation (spec 06).

Uses real filesystem + ChromaDB. LLM is mocked.
"""

import pytest


class TestReportGeneration:
    """Generate report artifacts from notebook sources (spec 06)."""

    def test_generate_report_creates_md_file(
        self, storage, test_username, mock_embedding_model, mock_llm_report,
        notebook_with_sources,
    ):
        from pipeline.reports import generate_report

        nb, _ = notebook_with_sources
        result = generate_report(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_report,
        )
        assert result["status"] == "ok"
        assert result["filename"].endswith(".md")

        # Verify file exists on disk
        artifacts = storage.list_artifacts(test_username, nb.id, "reports")
        assert result["filename"] in artifacts

    def test_report_has_structure(
        self, storage, test_username, mock_embedding_model, mock_llm_report,
        notebook_with_sources,
    ):
        """The report should contain Markdown headings."""
        from pipeline.reports import generate_report

        nb, _ = notebook_with_sources
        result = generate_report(
            username=test_username,
            notebook_id=nb.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_report,
        )
        path = storage.get_artifact_path(
            test_username, nb.id, "reports", result["filename"]
        )
        content = path.read_text()
        assert "#" in content  # Has Markdown headings

    def test_report_no_sources_returns_error(
        self, storage, test_username, test_notebook, mock_embedding_model, mock_llm_report,
    ):
        """Generating a report with no sources should return an error."""
        from pipeline.reports import generate_report

        result = generate_report(
            username=test_username,
            notebook_id=test_notebook.id,
            storage=storage,
            embedding_model=mock_embedding_model,
            llm=mock_llm_report,
        )
        assert result["status"] == "error"

    def test_multiple_reports_coexist(
        self, storage, test_username, mock_embedding_model, mock_llm_report,
        notebook_with_sources,
    ):
        """Multiple reports in the same notebook should all persist."""
        from pipeline.reports import generate_report

        nb, _ = notebook_with_sources
        r1 = generate_report(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_report,
        )
        r2 = generate_report(
            username=test_username, notebook_id=nb.id, storage=storage,
            embedding_model=mock_embedding_model, llm=mock_llm_report,
        )
        artifacts = storage.list_artifacts(test_username, nb.id, "reports")
        assert r1["filename"] in artifacts
        assert r2["filename"] in artifacts
        assert r1["filename"] != r2["filename"]
