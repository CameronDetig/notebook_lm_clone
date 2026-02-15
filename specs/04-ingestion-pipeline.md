# 04 — Ingestion Pipeline

> Upload documents or paste a URL; extract text, chunk it, embed it, and
> store it in the notebook's ChromaDB index.

## Status

Implemented — `pipeline/ingestion.py`, fully tested.

## Overview

The ingestion pipeline is responsible for turning raw inputs (PDF, PPTX, TXT
files, or a single-page URL) into searchable vector embeddings stored in
ChromaDB. Each source is processed independently and associated with
metadata that enables citations downstream (spec 05).

## Requirements

1. **MUST** support ingestion of PDF files.
2. **MUST** support ingestion of PPTX files.
3. **MUST** support ingestion of plain TXT files.
4. **MUST** support ingestion of a single-page URL (fetch → extract readable
   text).
5. **MUST** extract text content and preserve location metadata where
   possible (page number for PDF, slide number for PPTX).
6. **MUST** split extracted text into chunks using a LangChain text splitter.
7. **MUST** compute embeddings using `sentence-transformers/all-MiniLM-L6-v2`
   via the `SentenceTransformer` library.
8. **MUST** store chunks + embeddings + metadata in the notebook's ChromaDB
   persistent directory.
9. **MUST** save the raw upload via the storage service (spec 03).
10. **MUST** save the extracted plain text via the storage service.
11. **MUST** attach the following metadata to each chunk:
    - `source_name` — filename or URL title/domain
    - `source_type` — `pdf`, `pptx`, `txt`, or `url`
    - `loc` — page number, slide number, or URL string
12. **MUST** handle extraction errors gracefully (corrupt PDF, unreachable
    URL) and return a user-friendly error message.
13. **SHOULD** deduplicate: if the same filename is uploaded again, overwrite
    or warn rather than creating duplicate chunks.

## Technical Design

### Pipeline Flow

```
Input (file or URL)
  │
  ├─ PDF  → PyPDFLoader or pdfplumber → pages of text with page numbers
  ├─ PPTX → python-pptx → slides of text with slide numbers
  ├─ TXT  → read as UTF-8 → single block of text (loc = "full document")
  └─ URL  → requests + BeautifulSoup / trafilatura → extracted text (loc = URL)
  │
  ▼
Save raw file (storage.save_upload) + extracted text (storage.save_source)
  │
  ▼
LangChain RecursiveCharacterTextSplitter
  - chunk_size: 1000 characters (configurable)
  - chunk_overlap: 200 characters (configurable)
  - Each chunk inherits metadata from its parent page/slide
  │
  ▼
SentenceTransformer("all-MiniLM-L6-v2").encode(chunks)
  │
  ▼
ChromaDB collection.add(documents, embeddings, metadatas, ids)
  - Collection name: "sources" (one collection per notebook)
  - persist_directory from storage.get_chroma_dir()
```

### Text Extraction Details

| Format | Library             | Location metadata         |
| ------ | ------------------- | ------------------------- |
| PDF    | `PyPDFLoader` (LangChain) or `pdfplumber` | `page N` (0-indexed → 1-indexed) |
| PPTX   | `python-pptx`       | `slide N`                 |
| TXT    | Built-in `open()`   | `full document`           |
| URL    | `requests` + `trafilatura` or `BeautifulSoup` | The URL string |

### Chunk ID Strategy

Each chunk gets a deterministic ID:

```
<source_name>_chunk_<index>
```

This allows re-ingestion to overwrite existing chunks for the same source.

### Embedding Model Loading

The `SentenceTransformer` model should be loaded **once** at app startup and
reused across all ingestion calls (not reloaded per request).

## Data Model

### Chunk Metadata (stored in ChromaDB)

```json
{
  "source_name": "lecture-notes.pdf",
  "source_type": "pdf",
  "loc": "page 3"
}
```

### Files Written

| Path                                        | Content              |
| ------------------------------------------- | -------------------- |
| `<notebook>/uploads/<original_filename>`    | Raw uploaded file    |
| `<notebook>/sources/<source_name>.txt`      | Extracted plain text |
| `<notebook>/chroma/`                        | ChromaDB data files  |

## API / Interface

```python
def ingest_file(
    username: str,
    notebook_id: str,
    filename: str,
    file_bytes: bytes,
    storage: StorageService,
    embedding_model: SentenceTransformer,
) -> dict:
    """
    Process an uploaded file end-to-end.
    Returns {"status": "ok", "source_name": ..., "num_chunks": ...}
    or {"status": "error", "message": ...}.
    """

def ingest_url(
    username: str,
    notebook_id: str,
    url: str,
    storage: StorageService,
    embedding_model: SentenceTransformer,
) -> dict:
    """
    Fetch a URL, extract text, and ingest it.
    Returns same shape as ingest_file.
    """
```

## Dependencies

- Spec 03 (storage service) — file saves and Chroma directory.
- LangChain (`RecursiveCharacterTextSplitter`).
- `sentence-transformers` (`SentenceTransformer`).
- `chromadb`.
- `PyPDF2` or `pdfplumber` (PDF extraction).
- `python-pptx` (PPTX extraction).
- `requests` + `trafilatura` or `beautifulsoup4` (URL extraction).

## Acceptance Criteria

- [x] A PDF upload produces chunks with `source_type=pdf` and `loc=page N`.
- [x] A PPTX upload produces chunks with `source_type=pptx` and `loc=slide N`.
- [x] A TXT upload produces chunks with `source_type=txt`.
- [x] A URL ingestion fetches the page, extracts text, and produces chunks
      with `source_type=url` and `loc=<the URL>`.
- [x] Chunks are retrievable from ChromaDB by similarity query after
      ingestion.
- [x] The raw file is saved in `uploads/` and extracted text in `sources/`.
- [x] Chunk metadata includes `source_name`, `source_type`, and `loc`.
- [x] A corrupt/unreadable file returns an error dict, not an exception.
- [x] Re-uploading the same file overwrites its chunks (no duplicates).

## Open Questions

_None._
