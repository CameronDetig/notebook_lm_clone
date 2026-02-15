# 05 — Chat with RAG & Citations

> Ask questions about your notebook's sources and get answers with
> source-level citations.

## Status

Implemented — `pipeline/chat.py`, fully tested.

## Overview

The chat feature is the primary interaction mode. The user types a question,
the system retrieves relevant chunks from the notebook's ChromaDB index,
sends them alongside the question to the LLM (Groq via LangChain), and
returns an answer with citations pointing back to specific sources and
locations.

## Requirements

1. **MUST** retrieve the top-k most relevant chunks from the notebook's
   Chroma collection for each user question.
2. **MUST** send the retrieved chunks (with metadata) as context to the LLM.
3. **MUST** instruct the LLM to produce an answer **and** a list of
   citations.
4. **MUST** use LangChain with `ChatGroq` as the LLM provider.
5. **MUST** persist every message (user + assistant) to `messages.jsonl` via
   the storage service.
6. **MUST** include citation metadata in stored assistant messages.
7. **MUST** display chat history when a user returns to a notebook.
8. **SHOULD** use a configurable `top_k` value (default: 5).
9. **SHOULD** use a system prompt that constrains the LLM to answer based on
   the provided context and cite its sources.
10. **MAY** support streaming responses for better UX (not required for MVP).

## Technical Design

### RAG Flow

```
User question
  │
  ▼
Embed the question using SentenceTransformer (same model as ingestion)
  │
  ▼
ChromaDB collection.query(query_embeddings, n_results=top_k)
  → Returns: documents (chunk text), metadatas, distances
  │
  ▼
Build LangChain prompt:
  - System message: instructions + citation format
  - Context: retrieved chunks with metadata labels
  - Human message: user's question
  │
  ▼
ChatGroq.invoke(messages)
  │
  ▼
Parse LLM response → answer text + citations array
  │
  ▼
Persist user message + assistant message to messages.jsonl
  │
  ▼
Return to UI
```

### System Prompt (Template)

```
You are a helpful research assistant. Answer the user's question using ONLY
the provided source excerpts. If the sources do not contain enough
information, say so.

For every claim in your answer, cite the source using this format:
[Source: <source_name>, <loc>]

After your answer, provide a structured citations list in this exact JSON
format on its own line starting with "CITATIONS:":
CITATIONS: [{"source_name": "...", "source_type": "...", "loc": "...", "snippet": "..."}]

Source excerpts:
---
{context}
---
```

### Context Formatting

Each retrieved chunk is formatted as:

```
[Source: {source_name} | Type: {source_type} | Location: {loc}]
{chunk_text}
```

### Response Parsing

The assistant's response is parsed to separate:
1. **Answer text** — everything before `CITATIONS:`.
2. **Citations JSON** — the JSON array after `CITATIONS:`.

If the LLM does not produce valid `CITATIONS:` JSON, fall back to an empty
citations list (do not crash).

### Chat History in Prompt

For conversational context, include the last N messages (configurable,
default: 6) from `messages.jsonl` in the prompt so the LLM can reference
prior exchanges. These are appended before the current user question.

## Data Model

See spec 02 for the `messages.jsonl` schema. Each assistant message stored:

```json
{
  "role": "assistant",
  "content": "The answer text without the raw CITATIONS line.",
  "citations": [
    {
      "source_name": "lecture.pdf",
      "source_type": "pdf",
      "loc": "page 12",
      "snippet": "relevant text from the chunk"
    }
  ],
  "timestamp": "2025-01-15T10:30:00Z"
}
```

## API / Interface

```python
def chat(
    username: str,
    notebook_id: str,
    user_message: str,
    storage: StorageService,
    embedding_model: SentenceTransformer,
    llm: ChatGroq,
    top_k: int = 5,
    history_length: int = 6,
) -> dict:
    """
    Run the full RAG chat pipeline.
    Returns {
        "answer": "...",
        "citations": [...],
    }
    Also persists both user and assistant messages to storage.
    """
```

## Dependencies

- Spec 03 (storage service) — chat persistence, Chroma directory.
- Spec 04 (ingestion pipeline) — must have indexed sources first.
- LangChain (`ChatGroq`, prompt templates, message types).
- `langchain-groq`.
- `sentence-transformers` (same model instance as ingestion).
- `chromadb`.
- Environment variable: `GROQ_API_KEY`.

## Acceptance Criteria

- [x] A question about ingested content returns a relevant answer.
- [x] The answer includes inline citations in `[Source: ...]` format.
- [x] The response contains a parseable citations list.
- [x] Both user and assistant messages are appended to `messages.jsonl`.
- [x] Stored assistant messages include the citations array.
- [x] Returning to a notebook loads and displays prior chat history.
- [x] Asking a question with no ingested sources returns a message indicating
      no sources are available.
- [x] An LLM API failure (e.g., rate limit) returns a user-friendly error,
      not a stack trace.

## Open Questions

_None._
