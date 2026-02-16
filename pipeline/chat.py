"""
Chat with RAG & Citations (spec 05).

Retrieves relevant chunks from ChromaDB, sends them to the LLM with
the user's question, and parses the response for citations.
"""

import json
import re
from datetime import datetime, timezone

import chromadb
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from config import TOP_K, CHAT_HISTORY_LENGTH
from storage.service import StorageService


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are a helpful research assistant. Answer the user's question using ONLY \
the provided source excerpts. If the sources do not contain enough information, say so.

Cite sources using numbered references like [1] or [2, 3] that correspond to the \
source numbers below.

Source excerpts:
---
{context}
---"""


def _format_context(documents: list[str], metadatas: list[dict]) -> str:
    parts = []
    for i, (doc, meta) in enumerate(zip(documents, metadatas), 1):
        source = meta.get("source_name", "?")
        loc = meta.get("loc", "?")
        parts.append(f"[{i}] {source} — {loc}\n{doc}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Response parsing (kept for backward compatibility with tests)
# ---------------------------------------------------------------------------

def parse_llm_response(raw: str) -> tuple[str, list[dict]]:
    """
    Split an LLM response into (answer_text, citations_list).
    If CITATIONS: line is missing or malformed, citations = [].
    """
    marker = "CITATIONS:"
    idx = raw.find(marker)
    if idx == -1:
        return raw.strip(), []

    answer = raw[:idx].strip()
    json_str = raw[idx + len(marker):].strip()

    try:
        citations = json.loads(json_str)
        if not isinstance(citations, list):
            citations = []
    except (json.JSONDecodeError, ValueError):
        citations = []

    return answer, citations


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def chat(
    username: str,
    notebook_id: str,
    user_message: str,
    storage: StorageService,
    embedding_model,
    llm,
    top_k: int = TOP_K,
    history_length: int = CHAT_HISTORY_LENGTH,
) -> dict:
    """
    Run the full RAG chat pipeline.
    Returns {"answer": "...", "chunks": [...]}
    or {"status": "error", "message": "..."}.
    """
    try:
        chroma_dir = storage.get_chroma_dir(username, notebook_id)
        client = chromadb.PersistentClient(path=str(chroma_dir))

        # Check if sources collection exists
        try:
            collection = client.get_collection("sources")
            count = collection.count()
        except Exception:
            count = 0

        if count == 0:
            answer = "No sources have been added to this notebook yet. Please upload documents first."
            now = datetime.now(timezone.utc).isoformat()
            storage.append_chat_message(username, notebook_id, {
                "role": "user", "content": user_message, "timestamp": now,
            })
            storage.append_chat_message(username, notebook_id, {
                "role": "assistant", "content": answer, "chunks": [], "citations": [], "timestamp": now,
            })
            return {"answer": answer, "chunks": [], "citations": []}

        # Embed the question
        query_embedding = embedding_model.encode([user_message])[0]
        query_vector = (
            query_embedding.tolist()
            if hasattr(query_embedding, "tolist")
            else list(query_embedding)
        )

        # Retrieve relevant chunks
        results = collection.query(
            query_embeddings=[query_vector],
            n_results=min(top_k, count),
            include=["documents", "metadatas"],
        )

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]

        # Build numbered chunks list for the response
        chunks = []
        for i, (doc, meta) in enumerate(zip(documents, metadatas), 1):
            chunks.append({
                "id": i,
                "source_name": meta.get("source_name", "?"),
                "loc": meta.get("loc", "?"),
                "text": doc,
            })

        # Build context
        context = _format_context(documents, metadatas)
        system_msg = SystemMessage(content=_SYSTEM_PROMPT.format(context=context))

        # Load recent chat history
        history = storage.load_chat_history(username, notebook_id)
        history_messages = []
        for msg in history[-history_length:]:
            if msg["role"] == "user":
                history_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                history_messages.append(AIMessage(content=msg["content"]))

        # Build message list
        messages = [system_msg] + history_messages + [HumanMessage(content=user_message)]

        # Call LLM
        response = llm.invoke(messages)
        raw_answer = response.content.strip()
        answer, citations = parse_llm_response(raw_answer)
        if not citations:
            answer = raw_answer

        # Filter to only chunks actually cited in the answer — handles
        # [1], [2, 3], [1, 2, 3] etc.
        cited_ids = set()
        for m in re.finditer(r'\[([\d,\s]+)\]', answer):
            for num in m.group(1).split(","):
                num = num.strip()
                if num.isdigit():
                    cited_ids.add(int(num))
        cited_chunks = [c for c in chunks if c["id"] in cited_ids]

        # Persist messages
        now = datetime.now(timezone.utc).isoformat()
        storage.append_chat_message(username, notebook_id, {
            "role": "user", "content": user_message, "timestamp": now,
        })
        storage.append_chat_message(username, notebook_id, {
            "role": "assistant",
            "content": answer,
            "chunks": cited_chunks,
            "citations": citations,
            "timestamp": now,
        })

        return {"answer": answer, "chunks": cited_chunks, "citations": citations}

    except Exception as e:
        return {"status": "error", "message": f"Chat error: {e}"}
