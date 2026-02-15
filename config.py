"""
Centralized configuration for the NotebookLM Clone.

All tunables live here so they can be changed in one place.
Runtime secrets come from environment variables — never hardcode them.
"""

import os

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
BASE_DATA_DIR: str = os.environ.get("DATA_DIR", "/data/users")

# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"

# ---------------------------------------------------------------------------
# Text splitting (ingestion pipeline)
# ---------------------------------------------------------------------------
CHUNK_SIZE: int = 1000
CHUNK_OVERLAP: int = 200

# ---------------------------------------------------------------------------
# RAG retrieval
# ---------------------------------------------------------------------------
TOP_K: int = 5
CHAT_HISTORY_LENGTH: int = 6

# ---------------------------------------------------------------------------
# Artifact generation retrieval
# ---------------------------------------------------------------------------
ARTIFACT_TOP_K: int = 20

# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------
LLM_MODEL_NAME: str = os.environ.get("LLM_MODEL", "llama-3.3-70b-versatile")
