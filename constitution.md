# Constitution — NotebookLM Clone

> This document defines the rules, workflow, and principles that govern all
> development on this project. Every contributor (human or AI) **must** follow
> these guidelines. When in doubt, the constitution wins.

---

## 1. Spec-Driven Development

All work begins with a **specification** before any code is written.

### 1.1 Specification Files

- Specs live in `specs/` and are numbered: `01-*.md`, `02-*.md`, etc.
- Each spec is the **single source of truth** for its feature area.
- A spec must be **approved** (via PR review or explicit team agreement) before
  implementation starts.

### 1.2 Spec Format

Every spec follows this structure:

```
# Title
> One-line summary

## Status
Draft | Approved | Implemented | Deprecated

## Overview
What this feature does and why it exists.

## Requirements
Numbered, testable requirements (MUST / SHOULD / MAY).

## Technical Design
How it works — data flow, key functions, dependencies.

## Data Model
Schemas, file layouts, or database structures (if applicable).

## API / Interface
Public functions, Gradio callbacks, or endpoints exposed.

## Dependencies
Other specs or external services this depends on.

## Acceptance Criteria
Concrete conditions that prove the spec is fully implemented.

## Open Questions
Unresolved decisions (empty when status is Approved).
```

### 1.3 Spec Lifecycle

1. **Draft** — Author writes the spec; open for feedback.
2. **Approved** — Team agrees on the design; implementation may begin.
3. **Implemented** — All acceptance criteria pass; code is merged.
4. **Deprecated** — Superseded by a newer spec (link to replacement).

---

## 2. Implementation Workflow

### 2.1 Branch Strategy

| Branch          | Purpose                        |
| --------------- | ------------------------------ |
| `main`          | Production-ready, auto-deploys |
| `feature/<slug>`| One feature branch per spec    |

- Branch names reference the spec: `feature/04-ingestion-pipeline`.
- All work lands on `main` via **pull request** with at least one review.

### 2.2 Implementation Order

Specs are numbered to suggest a recommended build order based on
dependencies. The dependency graph is:

```
01-authentication
  └─▶ 02-multi-notebook-data-model
        └─▶ 03-storage-service
              ├─▶ 04-ingestion-pipeline
              ├─▶ 05-chat-rag-citations
              ├─▶ 06-artifact-reports
              ├─▶ 07-artifact-quizzes
              └─▶ 08-artifact-podcasts
09-ui-gradio (integrates all of the above)
10-deployment-ci-cd (wraps everything for production)
```

A spec **may not** be implemented until all of its dependencies are at least
**Approved** (and ideally **Implemented**).

### 2.3 Commit & PR Conventions

- Commit messages: `[spec-##] short description` (e.g., `[spec-04] add PDF text extraction`).
- PRs must reference the spec number in the title.
- PRs should include a checklist of the spec's acceptance criteria.

---

## 3. Code Principles

### 3.1 Separation of Concerns

- **Storage layer** (`storage/`): All filesystem and path logic.
  UI code never constructs paths directly.
- **Pipeline layer** (`pipeline/`): Ingestion, embedding, retrieval, generation.
  No Gradio imports here.
- **UI layer** (`app.py` + `ui/`): Gradio interface and callbacks only.
  Delegates all logic to storage and pipeline layers.

### 3.2 Configuration

- No hardcoded API keys. Ever.
- Runtime secrets come from **environment variables** (set via HF Space
  Secrets in production).
- Model names, chunk sizes, and other tunables live in a single `config.py`
  (or equivalent) so they can be changed in one place.

### 3.3 Security

- All user-facing paths **must** be resolved through the storage service to
  prevent path traversal.
- User data is isolated: one user cannot access another user's notebooks.
- Uploaded files are validated by extension before processing.

### 3.4 Error Handling

- Ingestion errors (bad PDF, unreachable URL) surface a user-friendly message
  in the Gradio UI — they do not crash the app.
- LLM/API failures (Groq rate limit, OpenAI TTS quota) are caught and
  displayed as warnings, not stack traces.

---

## 4. Tech Stack Constraints

The following choices are **locked** for this project:

| Layer              | Technology                                         |
| ------------------ | -------------------------------------------------- |
| Python             | 3.11                                               |
| Platform / UI      | Hugging Face Spaces + Gradio 5.x                   |
| Auth               | Hugging Face OAuth                                 |
| LLM orchestration  | LangChain (`langchain`, `langchain-groq`)          |
| LLM provider       | Groq (`ChatGroq`)                                  |
| Embeddings         | `sentence-transformers/all-MiniLM-L6-v2`           |
| Vector store       | ChromaDB (persistent, per-notebook)                |
| TTS                | OpenAI Audio API (TTS)                             |
| Persistent storage | HF Space `/data` mount                             |
| CI/CD              | GitHub Actions → HF Space deploy                   |

Do **not** swap these without a new spec justifying the change and team
approval.

---

## 5. Testing & Quality

- Each spec's acceptance criteria double as the minimum test surface.
- Integration tests should verify end-to-end flows (upload → embed → query →
  cited answer).
- The app must launch without errors on a fresh HF Space with only the
  required secrets configured.

---

## 6. AI-Assisted Development Rules

When using an AI coding assistant on this project:

1. **Always read before writing.** The AI must read relevant specs and
   existing code before generating new code.
2. **Spec compliance.** Generated code must satisfy the spec's requirements
   and acceptance criteria — not invent new features.
3. **One spec at a time.** Implement a single spec per session/PR to keep
   changes reviewable.
4. **No silent architecture changes.** If the AI discovers a spec conflict or
   a better design, it must surface the issue rather than silently diverge.

---

## 7. Glossary

| Term       | Meaning                                                    |
| ---------- | ---------------------------------------------------------- |
| Notebook   | An isolated workspace containing sources, chat, & artifacts|
| Source     | An uploaded document or URL that has been ingested          |
| Artifact   | A generated file (report, quiz, or podcast)                |
| Chunk      | A text segment stored in ChromaDB with metadata            |
| Citation   | A reference back to a specific source + location           |
