"""
Unit tests for centralized configuration (config.py).

Verifies that default values are sensible and that the config module
exposes the expected constants.
"""

import pytest


class TestConfigDefaults:
    """Verify config.py provides expected default values."""

    def test_default_chunk_size(self):
        from config import CHUNK_SIZE
        assert isinstance(CHUNK_SIZE, int)
        assert CHUNK_SIZE > 0
        assert CHUNK_SIZE == 1000  # Per spec 04

    def test_default_chunk_overlap(self):
        from config import CHUNK_OVERLAP
        assert isinstance(CHUNK_OVERLAP, int)
        assert CHUNK_OVERLAP >= 0
        assert CHUNK_OVERLAP == 200  # Per spec 04

    def test_default_top_k(self):
        from config import TOP_K
        assert isinstance(TOP_K, int)
        assert TOP_K > 0
        assert TOP_K == 5  # Per spec 05

    def test_embedding_model_name(self):
        from config import EMBEDDING_MODEL_NAME
        assert EMBEDDING_MODEL_NAME == "sentence-transformers/all-MiniLM-L6-v2"

    def test_base_data_dir(self):
        from config import BASE_DATA_DIR
        assert isinstance(BASE_DATA_DIR, str)
        assert len(BASE_DATA_DIR) > 0
