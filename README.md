---
title: NotebookLM Clone
emoji: "\U0001F4D3"
colorFrom: blue
colorTo: purple
sdk: gradio
sdk_version: "5.50.0"
python_version: "3.11"
app_file: app.py
fullWidth: true
hf_oauth: true
---

# NotebookLM Clone

A multi-user research notebook app inspired by Google's NotebookLM. Upload documents (PDF, PPTX, TXT) or paste URLs, chat with your sources via RAG, and generate study artifacts — reports, quizzes, and podcasts.

## Features

- **HF OAuth login** — each user gets isolated storage
- **Multi-notebook** — organize sources into separate workspaces
- **Source ingestion** — PDF, PPTX, TXT files and single-page URLs
- **RAG chat** — ask questions and get cited answers from your sources
- **Reports** — generate structured study guides / summaries
- **Quizzes** — multiple choice + short answer with answer key
- **Podcasts** — AI-generated script + OpenAI TTS audio

## Tech Stack

| Layer | Technology |
|-------|-----------|
| UI | Gradio 5.x |
| LLM | LangChain + Groq (Llama 3.3 70B) |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| Vector store | ChromaDB |
| TTS | OpenAI Audio API (TTS) |
| Hosting | Hugging Face Spaces |

## Local Development

```bash
# Clone the repo
git clone <repo-url> && cd notebook_lm_clone

# Install dependencies
pip install -r requirements.txt

# Copy and fill in your keys
cp .env.example .env

# Run locally (uses DEV_USERNAME instead of HF OAuth)
export DEV_USERNAME=localdev
export DATA_DIR=./data/users
export GROQ_API_KEY=your-key
export OPENAI_API_KEY=your-key
python app.py
```

## Running Tests

```bash
# Generate test fixtures (first time only)
pip install reportlab
python tests/generate_fixtures.py

# Run all tests
pytest -v

# Run by category
pytest -m unit
pytest -m integration
pytest -m e2e
pytest -m security
```

## Deployment

Pushes to `main` auto-deploy to HF Spaces via GitHub Actions. See `.env.example` for where to configure each secret and variable.

## Project Structure

```
app.py                  # Gradio entry point
config.py               # Centralized configuration
storage/                # Filesystem abstraction (spec 03)
pipeline/               # Ingestion, chat, artifact generation (specs 04-08)
ui/                     # Gradio UI components (spec 09)
tests/                  # Unit, integration, E2E, security tests
specs/                  # Specification documents
```
