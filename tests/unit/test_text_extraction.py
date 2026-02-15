"""
Unit tests for text extraction helpers (spec 04).

Each extractor takes raw bytes (or a URL) and returns structured text
with location metadata. External HTTP calls are mocked.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestPDFExtraction:
    """Extract text + page numbers from PDF files."""

    def test_extract_pdf_text_and_pages(self, sample_pdf_bytes):
        """PDF extraction returns pages with page numbers."""
        from pipeline.ingestion import extract_pdf

        pages = extract_pdf(sample_pdf_bytes)
        assert len(pages) >= 2
        # Each page should be a dict with 'text' and 'loc'
        assert "text" in pages[0]
        assert "loc" in pages[0]
        assert "page" in pages[0]["loc"].lower()

    def test_extract_corrupt_pdf_returns_error(self):
        """Corrupt bytes should return an error, not raise."""
        from pipeline.ingestion import extract_pdf

        result = extract_pdf(b"this is not a pdf")
        # Should indicate an error — either via return dict or empty list
        assert result == [] or (isinstance(result, dict) and result.get("status") == "error")


class TestPPTXExtraction:
    """Extract text + slide numbers from PPTX files."""

    def test_extract_pptx_text_and_slides(self, sample_pptx_bytes):
        """PPTX extraction returns slides with slide numbers."""
        from pipeline.ingestion import extract_pptx

        slides = extract_pptx(sample_pptx_bytes)
        assert len(slides) >= 2
        assert "text" in slides[0]
        assert "loc" in slides[0]
        assert "slide" in slides[0]["loc"].lower()


class TestTXTExtraction:
    """Extract text from plain TXT files."""

    def test_extract_txt_text(self, sample_txt_bytes):
        """TXT extraction returns the full text content."""
        from pipeline.ingestion import extract_txt

        result = extract_txt(sample_txt_bytes)
        assert len(result) >= 1
        assert "text" in result[0]
        assert len(result[0]["text"]) > 0

    def test_extract_empty_file_returns_error(self):
        """Empty file should be handled gracefully."""
        from pipeline.ingestion import extract_txt

        result = extract_txt(b"")
        assert result == [] or (isinstance(result, dict) and result.get("status") == "error")


class TestURLExtraction:
    """Extract text from a single URL (mocked HTTP)."""

    @patch("pipeline.ingestion.requests.get")
    def test_extract_url_text(self, mock_get):
        """URL extraction fetches the page and returns text."""
        from pipeline.ingestion import extract_url

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = """
        <html><body>
            <h1>Test Article</h1>
            <p>This is the main content of the article about machine learning.</p>
        </body></html>
        """
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = extract_url("https://example.com/article")
        assert len(result) >= 1
        assert "text" in result[0]
        assert len(result[0]["text"]) > 0
