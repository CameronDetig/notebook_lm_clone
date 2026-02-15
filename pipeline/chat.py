"""
Chat with RAG & Citations (spec 05).

Retrieves relevant chunks from ChromaDB, sends them to the LLM with
the user's question, and parses the response for citations.
"""

import json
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

For every claim in your answer, cite the source using this format:
[Source: <source_name>, <loc>]

After your answer, provide a structured citations list in this exact JSON \
format on its own line starting with "CITATIONS:":
CITATIONS: [{{"source_name": "...", "source_type": "...", "loc": "...", "snippet": "..."}}]

Source excerpts:
---
{context}
---"""


def _format_context(documents: list[str], metadatas: list[dict]) -> str:
    parts = []
    for doc, meta in zip(documents, metadatas):
        header = (
            f"[Source: {meta.get('source_name', '?')} | "
            f"Type: {meta.get('source_type', '?')} | "
            f"Location: {meta.get('loc', '?')}]"
        )
        parts.append(f"{header}\n{doc}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Response parsing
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
    Returns {"answer": "...", "citations": [...]}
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
                "role": "assistant", "content": answer, "citations": [], "timestamp": now,
            })
            return {"answer": answer, "citations": []}

        # Embed the question
        query_embedding = embedding_model.encode([user_message])[0]

        # Retrieve relevant chunks
        results = collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=min(top_k, count),
            include=["documents", "metadatas"],
        )

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]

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
        raw_content = response.content

        # Parse response
        answer, citations = parse_llm_response(raw_content)

        # Persist messages
        now = datetime.now(timezone.utc).isoformat()
        storage.append_chat_message(username, notebook_id, {
            "role": "user", "content": user_message, "timestamp": now,
        })
        storage.append_chat_message(username, notebook_id, {
            "role": "assistant", "content": answer, "citations": citations, "timestamp": now,
        })

        return {"answer": answer, "citations": citations}

    except Exception as e:
        return {"status": "error", "message": f"Chat error: {e}"}
