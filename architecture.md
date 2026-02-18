# NotebookLM Clone — Architecture

## System Overview

```mermaid
graph TB
    subgraph Client["Browser"]
        UI["Gradio UI\nui/components.py"]
    end

    subgraph HF["Hugging Face Spaces"]
        subgraph App["app.py — Entry Point"]
            STORAGE_SING["StorageService singleton"]
            EMBED_SING["SentenceTransformer singleton"]
            LLM_SING["ChatGroq singleton"]
        end

        subgraph UI_Layer["UI Layer"]
            UI
        end

        subgraph Pipeline["Pipeline Layer"]
            INGEST["Ingestion\npipeline/ingestion.py"]
            CHAT["RAG Chat\npipeline/chat.py"]
            REPORTS["Reports\npipeline/reports.py"]
            QUIZZES["Quizzes\npipeline/quizzes.py"]
            PODCASTS["Podcasts\npipeline/podcasts.py"]
            RETRIEVAL["Shared Retrieval\npipeline/_retrieval.py"]
        end

        subgraph Storage["Storage Layer"]
            SVC["StorageService\nstorage/service.py"]
            subgraph PersistentDisk["/data/users/  (HF persistent volume)"]
                IDX["notebooks/index.json\n(notebook metadata)"]
                UPLOADS["uploads/\n(raw files)"]
                SOURCES["sources/\n(extracted text)"]
                CHROMA["chroma/\n(ChromaDB vectors)"]
                CHAT_HIST["chat/messages.jsonl\n(chat history)"]
                ARTIFACTS["artifacts/\nreports/ quizzes/ podcasts/"]
            end
        end
    end

    subgraph External["External Services"]
        HF_OAUTH["HF OAuth\n(user login)"]
        GROQ["Groq API\nLlama 3.3 70B"]
        OPENAI_TTS["OpenAI Audio API\n(TTS)"]
    end

    UI -->|"file upload / URL"| INGEST
    UI -->|"chat message"| CHAT
    UI -->|"generate"| REPORTS
    UI -->|"generate"| QUIZZES
    UI -->|"generate"| PODCASTS

    INGEST --> SVC
    CHAT --> SVC
    REPORTS --> SVC
    QUIZZES --> SVC
    PODCASTS --> SVC

    REPORTS --> RETRIEVAL
    QUIZZES --> RETRIEVAL
    PODCASTS --> RETRIEVAL
    RETRIEVAL --> CHROMA

    CHAT -->|"embed query"| EMBED_SING
    INGEST -->|"embed chunks"| EMBED_SING
    RETRIEVAL -->|"embed query"| EMBED_SING

    CHAT -->|"LLM call"| LLM_SING
    REPORTS -->|"LLM call"| LLM_SING
    QUIZZES -->|"LLM call"| LLM_SING
    PODCASTS -->|"LLM call + TTS"| LLM_SING

    LLM_SING --> GROQ
    PODCASTS --> OPENAI_TTS
    UI <-->|"login / profile"| HF_OAUTH

    SVC --> IDX
    SVC --> UPLOADS
    SVC --> SOURCES
    SVC --> CHROMA
    SVC --> CHAT_HIST
    SVC --> ARTIFACTS
```

---

## Request Flows

### File Ingestion

```mermaid
sequenceDiagram
    actor User
    participant UI as Gradio UI
    participant Ingest as pipeline/ingestion.py
    participant Storage as StorageService
    participant Embed as SentenceTransformer
    participant Chroma as ChromaDB

    User->>UI: Upload PDF / PPTX / TXT
    UI->>Ingest: ingest_file(username, nb_id, filename, bytes)
    Ingest->>Storage: save_upload() — raw file
    Ingest->>Ingest: extract_pdf/pptx/txt() — text + page locs
    Ingest->>Storage: save_source() — extracted .txt
    Ingest->>Ingest: RecursiveCharacterTextSplitter (1000 / 200)
    Ingest->>Embed: encode(chunks) → vectors
    Ingest->>Chroma: upsert(ids, docs, embeddings, metadatas)
    Ingest->>Chroma: delete stale chunks (re-ingestion)
    Ingest-->>UI: {status, source_name, num_chunks}
    UI-->>User: "Ingested doc.pdf (42 chunks)"
```

### RAG Chat

```mermaid
sequenceDiagram
    actor User
    participant UI as Gradio UI
    participant Chat as pipeline/chat.py
    participant Embed as SentenceTransformer
    participant Chroma as ChromaDB
    participant LLM as Groq LLM
    participant Storage as StorageService

    User->>UI: Send message
    UI->>Chat: chat(username, nb_id, message, ...)
    Chat->>Embed: encode(question) → query vector
    Chat->>Chroma: query(vector, top_k=5)
    Chroma-->>Chat: top-K {documents, metadatas}
    Chat->>Chat: number chunks [1]…[N], format context
    Chat->>Storage: load_chat_history() — last 6 turns
    Chat->>LLM: [system+context] + history + question
    LLM-->>Chat: answer with inline [N] citations
    Chat->>Chat: regex extract cited IDs → filter chunks
    Chat->>Storage: append_chat_message() × 2
    Chat-->>UI: {answer, chunks (cited only)}
    UI-->>User: answer + collapsible Sources [1] [2]…
```

### Artifact Generation (Report / Quiz / Podcast)

```mermaid
sequenceDiagram
    actor User
    participant UI as Gradio UI
    participant Gen as pipeline/reports.py<br/>quizzes.py  podcasts.py
    participant Retrieval as pipeline/_retrieval.py
    participant Embed as SentenceTransformer
    participant Chroma as ChromaDB
    participant LLM as Groq LLM
    participant TTS as OpenAI TTS
    participant Storage as StorageService

    User->>UI: Click "Generate"
    UI->>Gen: generate_*(username, nb_id, storage, embed, llm)
    Gen->>Retrieval: retrieve_context(top_k=20)
    Retrieval->>Embed: encode("summarize key topics") → vector
    Retrieval->>Chroma: query(vector, n=20)
    Chroma-->>Retrieval: top-20 chunks
    Retrieval-->>Gen: formatted context string
    Gen->>LLM: system prompt + context
    LLM-->>Gen: markdown artifact text
    Gen->>Storage: save_artifact(kind, filename, text)
    Note over Gen,TTS: Podcasts only
    Gen->>TTS: POST /v1/audio/speech (text → MP3)
    TTS-->>Gen: MP3 bytes
    Gen->>Storage: save_artifact("podcasts", *.mp3, bytes)
    Gen-->>UI: {status, filename(s)}
    UI-->>User: content viewer + download link
```

---

## Directory Layout

```
notebook_lm_clone/
├── app.py                          # Entry point — singletons + Gradio launch
├── config.py                       # All tunables (chunk size, top-k, model names…)
│
├── storage/
│   ├── __init__.py
│   ├── service.py                  # StorageService — all filesystem ops, path traversal protection
│   └── exceptions.py               # StorageError, NotebookNotFoundError, PathTraversalError
│
├── pipeline/
│   ├── ingestion.py                # PDF/PPTX/TXT/URL → chunks → ChromaDB
│   ├── chat.py                     # RAG chat with numbered citations
│   ├── _retrieval.py               # Shared broad retrieval for artifact generators
│   ├── reports.py                  # Report artifact generator
│   ├── quizzes.py                  # Quiz artifact generator
│   └── podcasts.py                 # Podcast script + OpenAI TTS audio
│
├── ui/
│   └── components.py               # Full Gradio Blocks UI + all callbacks
│
├── tests/
│   ├── unit/                       # 46 unit tests (storage, pipeline, config)
│   ├── integration/                # End-to-end pipeline tests
│   ├── e2e/                        # Full app flow tests
│   ├── security/                   # Path traversal + input validation tests
│   └── generate_fixtures.py        # Creates test PDFs/PPTXs via reportlab
│
├── .github/workflows/deploy.yml    # CI: run unit tests → push to HF Space
├── README.md
├── requirements.txt
└── .env.example
```

---

## Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Vector store | ChromaDB `PersistentClient` | On-disk, no external service needed |
| Embeddings | `all-MiniLM-L6-v2` (local) | No API cost, fast, good quality |
| LLM | Groq (Llama 3.3 70B) | Fast inference, generous free tier |
| TTS | OpenAI Audio API | Reliable, pay-per-use |
| Auth | HF OAuth | Native to HF Spaces, no extra infrastructure |
| Storage | Plain filesystem under `/data/` | Simple, HF persistent volume, no DB dependency |
| Index writes | tempfile + `os.replace` | Atomic — crash-safe |
| Citation style | Inline `[N]` filtered to cited-only | Clean UX, avoids hallucinated source lists |
