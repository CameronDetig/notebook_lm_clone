"""
Unit tests for citation response parsing (spec 05).

The chat pipeline parses LLM responses that contain an answer followed by
a CITATIONS: line with a JSON array. These tests verify that parsing logic
in isolation.
"""

import json

import pytest


class TestCitationParsing:
    """Tests for the parse_llm_response helper (pipeline/chat.py)."""

    def test_parse_valid_citations_json(self):
        """A well-formed response produces answer text and a citations list."""
        from pipeline.chat import parse_llm_response

        raw = (
            "The answer is 42. [Source: doc.pdf, page 3]\n\n"
            'CITATIONS: [{"source_name": "doc.pdf", "source_type": "pdf", '
            '"loc": "page 3", "snippet": "the answer is 42"}]'
        )
        answer, citations = parse_llm_response(raw)
        assert "The answer is 42" in answer
        assert len(citations) == 1
        assert citations[0]["source_name"] == "doc.pdf"

    def test_parse_missing_citations_returns_empty(self):
        """If the LLM omits the CITATIONS line, return empty list (don't crash)."""
        from pipeline.chat import parse_llm_response

        raw = "Just a plain answer with no citations."
        answer, citations = parse_llm_response(raw)
        assert answer == "Just a plain answer with no citations."
        assert citations == []

    def test_parse_malformed_json_returns_empty(self):
        """If the CITATIONS JSON is broken, return empty list."""
        from pipeline.chat import parse_llm_response

        raw = "Answer here.\n\nCITATIONS: [not valid json{{"
        answer, citations = parse_llm_response(raw)
        assert "Answer here" in answer
        assert citations == []

    def test_parse_separates_answer_and_citations(self):
        """The answer text should NOT contain the raw CITATIONS line."""
        from pipeline.chat import parse_llm_response

        raw = (
            "First paragraph.\n\nSecond paragraph.\n\n"
            'CITATIONS: [{"source_name": "a.txt", "source_type": "txt", '
            '"loc": "full document", "snippet": "text"}]'
        )
        answer, citations = parse_llm_response(raw)
        assert "CITATIONS:" not in answer
        assert "First paragraph" in answer
        assert "Second paragraph" in answer

    def test_parse_citations_with_all_fields(self):
        """Each citation object has source_name, source_type, loc, snippet."""
        from pipeline.chat import parse_llm_response

        raw = (
            "Answer.\n\n"
            'CITATIONS: [{"source_name": "slides.pptx", "source_type": "pptx", '
            '"loc": "slide 2", "snippet": "key concept here"}]'
        )
        _, citations = parse_llm_response(raw)
        c = citations[0]
        assert "source_name" in c
        assert "source_type" in c
        assert "loc" in c
        assert "snippet" in c
