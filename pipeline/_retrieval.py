"""
Shared retrieval helper for artifact generators (specs 06-08).

Retrieves a broad set of chunks from ChromaDB for generation tasks.
"""

import chromadb

from config import ARTIFACT_TOP_K
from storage.service import StorageService


def retrieve_context(
    username: str,
    notebook_id: str,
    storage: StorageService,
    embedding_model,
    query: str = "summarize the key topics and concepts",
    top_k: int = ARTIFACT_TOP_K,
) -> tuple[str, bool]:
    """
    Retrieve chunks from the notebook's ChromaDB and format as context.
    Returns (formatted_context, has_sources).
    """
    chroma_dir = storage.get_chroma_dir(username, notebook_id)
    client = chromadb.PersistentClient(path=str(chroma_dir))

    try:
        collection = client.get_collection("sources")
        count = collection.count()
    except Exception:
        return "", False

    if count == 0:
        return "", False

    query_embedding = embedding_model.encode([query])[0]
    query_vector = (
        query_embedding.tolist()
        if hasattr(query_embedding, "tolist")
        else list(query_embedding)
    )
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, count),
        include=["documents", "metadatas"],
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    parts = []
    for doc, meta in zip(documents, metadatas):
        header = (
            f"[Source: {meta.get('source_name', '?')} | "
            f"Type: {meta.get('source_type', '?')} | "
            f"Location: {meta.get('loc', '?')}]"
        )
        parts.append(f"{header}\n{doc}")

    return "\n\n".join(parts), True
