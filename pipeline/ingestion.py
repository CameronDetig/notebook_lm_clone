"""
Ingestion pipeline (spec 04).

Extracts text from PDF/PPTX/TXT/URL, chunks it, embeds it,
and stores it in the notebook's ChromaDB index.
"""

import io
import os
import base64
import re
import zlib
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import chromadb
import requests
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHUNK_SIZE, CHUNK_OVERLAP
from storage.service import StorageService


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------

def _extract_pdf_fallback(file_bytes: bytes) -> list[dict]:
    """
    Lightweight PDF text extraction fallback when pdfplumber is unavailable.
    Handles common ReportLab-style ASCII85 + Flate streams.
    """
    pages: list[dict] = []

    def _decode_stream(data: bytes) -> bytes | None:
        raw = data.strip(b"\r\n")
        # Try raw zlib first.
        try:
            return zlib.decompress(raw)
        except Exception:
            pass

        # Try ASCII85 (Adobe) + zlib (common in ReportLab PDFs).
        try:
            decoded = base64.a85decode(raw, adobe=True)
            return zlib.decompress(decoded)
        except Exception:
            return None

    def _clean_token(token: bytes) -> str:
        txt = token.decode("latin-1", errors="ignore")
        txt = txt.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
        return txt.strip()

    for m in re.finditer(rb"stream\r?\n", file_bytes):
        start = m.end()
        end = file_bytes.find(b"endstream", start)
        if end == -1:
            continue

        decoded = _decode_stream(file_bytes[start:end])
        if not decoded:
            continue

        # Pull literal PDF text-show tokens "(... ) Tj"
        tokens = re.findall(rb"\((.*?)\)\s*Tj", decoded)
        lines = []
        for t in tokens:
            cleaned = _clean_token(t)
            if cleaned:
                lines.append(cleaned)
        if lines:
            pages.append({
                "text": "\n".join(lines),
                "loc": f"page {len(pages) + 1}",
            })

    return pages


def extract_pdf(file_bytes: bytes) -> list[dict]:
    """Extract text from PDF bytes. Returns list of {text, loc} per page."""
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append({"text": text, "loc": f"page {i + 1}"})
        if pages:
            return pages
    except Exception:
        pass
    return _extract_pdf_fallback(file_bytes)


def _extract_pptx_fallback(file_bytes: bytes) -> list[dict]:
    """
    Lightweight PPTX extraction fallback via zipped slide XML files.
    """
    slides: list[dict] = []
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            names = [
                n for n in zf.namelist()
                if n.startswith("ppt/slides/slide") and n.endswith(".xml")
            ]
            def _slide_sort_key(name: str) -> tuple[int, str]:
                match = re.search(r"slide(\d+)\.xml$", name)
                if match:
                    return (int(match.group(1)), name)
                return (10**9, name)

            names.sort(key=_slide_sort_key)

            for i, name in enumerate(names, 1):
                xml_bytes = zf.read(name)
                root = ET.fromstring(xml_bytes)
                texts = []
                for node in root.iter():
                    if node.tag.endswith("}t") and node.text and node.text.strip():
                        texts.append(node.text.strip())
                if texts:
                    slides.append({"text": "\n".join(texts), "loc": f"slide {i}"})
    except Exception:
        return []
    return slides


def extract_pptx(file_bytes: bytes) -> list[dict]:
    """Extract text from PPTX bytes. Returns list of {text, loc} per slide."""
    try:
        from pptx import Presentation
        prs = Presentation(io.BytesIO(file_bytes))
        slides = []
        for i, slide in enumerate(prs.slides):
            text_parts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    text_parts.append(shape.text_frame.text)
            text = "\n".join(text_parts)
            if text.strip():
                slides.append({"text": text, "loc": f"slide {i + 1}"})
        if slides:
            return slides
    except Exception:
        pass
    return _extract_pptx_fallback(file_bytes)


def extract_txt(file_bytes: bytes) -> list[dict]:
    """Extract text from TXT bytes. Returns list with single entry."""
    try:
        text = file_bytes.decode("utf-8").strip()
        if not text:
            return []
        return [{"text": text, "loc": "full document"}]
    except Exception:
        return []


def extract_url(url: str) -> list[dict]:
    """Fetch URL, extract readable text. Returns list with single entry."""
    try:
        resp = requests.get(
            url, timeout=15,
            headers={"User-Agent": "NotebookLM-Clone/1.0"},
        )
        resp.raise_for_status()
        html = resp.text

        # Try trafilatura first, fall back to simple HTML stripping
        try:
            import trafilatura
            text = trafilatura.extract(html) or ""
        except ImportError:
            from html.parser import HTMLParser

            class _TagStripper(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.parts: list[str] = []

                def handle_data(self, data):
                    self.parts.append(data)

            stripper = _TagStripper()
            stripper.feed(html)
            text = " ".join(stripper.parts)

        text = text.strip()
        if not text:
            return []
        return [{"text": text, "loc": url}]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Chunking + embedding + storage
# ---------------------------------------------------------------------------

def _get_source_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {".pdf": "pdf", ".pptx": "pptx", ".txt": "txt"}.get(ext, "txt")


def _chunk_and_store(
    pages: list[dict],
    source_name: str,
    source_type: str,
    chroma_dir: Path,
    embedding_model,
) -> int:
    """Split extracted pages into chunks, embed, and store in ChromaDB."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )

    all_chunks: list[str] = []
    all_metadatas: list[dict] = []
    all_ids: list[str] = []

    for page in pages:
        splits = splitter.split_text(page["text"])
        for j, chunk_text in enumerate(splits):
            chunk_id = f"{source_name}_chunk_{len(all_ids)}"
            all_chunks.append(chunk_text)
            all_metadatas.append({
                "source_name": source_name,
                "source_type": source_type,
                "loc": page["loc"],
            })
            all_ids.append(chunk_id)

    if not all_chunks:
        return 0

    embeddings = embedding_model.encode(all_chunks)
    embedding_vectors = [
        e.tolist() if hasattr(e, "tolist") else list(e)
        for e in embeddings
    ]

    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.get_or_create_collection("sources")

    # Upsert for deduplication — same IDs get overwritten
    collection.upsert(
        ids=all_ids,
        documents=all_chunks,
        embeddings=embedding_vectors,
        metadatas=all_metadatas,
    )

    # Delete any old chunks from the same source that are beyond the current count
    # (handles re-ingestion where the new version has fewer chunks)
    existing = collection.get(where={"source_name": source_name})
    stale_ids = [
        eid for eid in existing["ids"]
        if eid not in set(all_ids)
    ]
    if stale_ids:
        collection.delete(ids=stale_ids)

    return len(all_chunks)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def ingest_file(
    username: str,
    notebook_id: str,
    filename: str,
    file_bytes: bytes,
    storage: StorageService,
    embedding_model,
) -> dict:
    """
    Process an uploaded file end-to-end.
    Returns {"status": "ok", "source_name": ..., "num_chunks": ...}
    or {"status": "error", "message": ...}.
    """
    try:
        # Save raw upload
        storage.save_upload(username, notebook_id, filename, file_bytes)

        # Extract text
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            pages = extract_pdf(file_bytes)
        elif ext == ".pptx":
            pages = extract_pptx(file_bytes)
        elif ext == ".txt":
            pages = extract_txt(file_bytes)
        else:
            return {"status": "error", "message": f"Unsupported file type: {ext}"}

        if not pages:
            return {"status": "error", "message": f"Could not extract text from {filename}"}

        # Save extracted text
        full_text = "\n\n".join(p["text"] for p in pages)
        source_txt_name = Path(filename).stem + ".txt"
        storage.save_source(username, notebook_id, source_txt_name, full_text)

        # Chunk, embed, store
        source_type = _get_source_type(filename)
        chroma_dir = storage.get_chroma_dir(username, notebook_id)
        num_chunks = _chunk_and_store(
            pages, filename, source_type, chroma_dir, embedding_model,
        )

        return {"status": "ok", "source_name": filename, "num_chunks": num_chunks}

    except Exception as e:
        return {"status": "error", "message": str(e)}


def ingest_url(
    username: str,
    notebook_id: str,
    url: str,
    storage: StorageService,
    embedding_model,
) -> dict:
    """
    Fetch a URL, extract text, and ingest it.
    Returns same shape as ingest_file.
    """
    try:
        pages = extract_url(url)
        if not pages:
            return {"status": "error", "message": f"Could not extract text from {url}"}

        # Derive a source name from the URL
        parsed = urlparse(url)
        source_name = parsed.netloc + parsed.path.rstrip("/")
        source_name = source_name.replace("/", "_")
        if not source_name:
            source_name = "url_source"

        # Save extracted text as a source
        full_text = "\n\n".join(p["text"] for p in pages)
        storage.save_source(username, notebook_id, source_name + ".txt", full_text)

        # Chunk, embed, store
        chroma_dir = storage.get_chroma_dir(username, notebook_id)
        num_chunks = _chunk_and_store(
            pages, source_name, "url", chroma_dir, embedding_model,
        )

        return {"status": "ok", "source_name": source_name, "num_chunks": num_chunks}

    except Exception as e:
        return {"status": "error", "message": str(e)}
