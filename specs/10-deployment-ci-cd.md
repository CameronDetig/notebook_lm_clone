# 10 — Deployment & CI/CD

> GitHub-based collaboration with automated deployment to Hugging Face
> Spaces via GitHub Actions.

## Status

Implemented — `requirements.txt`, `.github/workflows/deploy.yml`, `.gitignore`.

## Overview

The codebase lives on GitHub. Contributors collaborate via branches and pull
requests. When code is merged to `main`, a GitHub Actions workflow
automatically deploys the application to the Hugging Face Space. API keys
and secrets are managed through HF Space Secrets (for runtime) and GitHub
Actions Secrets (for deployment).

## Requirements

1. **MUST** use GitHub as the source code repository.
2. **MUST** deploy to Hugging Face Spaces automatically on push/merge to
   `main`.
3. **MUST** use GitHub Actions for the CI/CD pipeline.
4. **MUST** store runtime API keys (Groq, ElevenLabs) as HF Space Secrets.
5. **MUST** store deployment credentials (HF token) as GitHub Actions
   Secrets.
6. **MUST NOT** commit API keys, tokens, or secrets to the repository.
7. **SHOULD** include a basic CI step (linting or smoke test) before deploy.
8. **SHOULD** include a `requirements.txt` (or equivalent) that pins
   dependency versions.
9. **MUST** include a `README.md` in the repo with setup instructions.

## Technical Design

### Repository Structure

```
notebook_lm_clone/
├── specs/                    # Specification documents
├── constitution.md           # Project workflow rules
├── app.py                    # Gradio app entry point
├── config.py                 # Centralized configuration
├── storage/
│   ├── __init__.py
│   ├── service.py
│   └── exceptions.py
├── pipeline/
│   ├── __init__.py
│   ├── ingestion.py
│   ├── chat.py
│   ├── reports.py
│   ├── quizzes.py
│   └── podcasts.py
├── ui/
│   ├── __init__.py
│   └── components.py         # Gradio UI building blocks
├── requirements.txt
├── .github/
│   └── workflows/
│       └── deploy.yml
├── .gitignore
└── README.md
```

### GitHub Actions Workflow (`deploy.yml`)

```yaml
name: Deploy to HF Space

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Push to Hugging Face Space
        uses: JacobLinCool/huggingface-spaces-deploy@v1
        # Or use the official HF approach:
        # git push to the HF Space repo
        with:
          hf_token: ${{ secrets.HF_TOKEN }}
          space_id: <org-or-user>/<space-name>
```

Alternative deploy approach (direct git push):

```yaml
      - name: Deploy to HF Space
        env:
          HF_TOKEN: ${{ secrets.HF_TOKEN }}
        run: |
          git remote add hf https://<username>:${HF_TOKEN}@huggingface.co/spaces/<space-id>
          git push hf main --force
```

### Secrets Configuration

| Secret             | Where Stored          | Purpose                     |
| ------------------ | --------------------- | --------------------------- |
| `GROQ_API_KEY`     | HF Space Secrets      | LLM API access              |
| `ELEVENLABS_API_KEY`| HF Space Secrets     | TTS API access              |
| `HF_TOKEN`         | GitHub Actions Secrets| Deploy push to HF Space     |

### `.gitignore`

```
__pycache__/
*.pyc
.env
/data/
*.mp3
.chroma/
```

### `requirements.txt` (Expected Dependencies)

```
gradio>=5.0,<6.0
langchain
langchain-groq
sentence-transformers
chromadb
pdfplumber
python-pptx
trafilatura
beautifulsoup4
requests
elevenlabs
```

Pin exact patch versions before first deploy.

### HF Space Configuration

The Space requires a `README.md` header:

```yaml
---
title: NotebookLM Clone
emoji: 📓
sdk: gradio
sdk_version: "5.12.0"
python_version: "3.11"
app_file: app.py
---
```

Runtime configuration:
- Python version: **3.11**
- Gradio SDK version: **5.x**
- Persistent storage: enabled (provides `/data` mount)
- Secrets: `GROQ_API_KEY`, `ELEVENLABS_API_KEY`

## Data Model

No new data model — this spec concerns infrastructure only.

## API / Interface

No programmatic API — this spec defines the deployment pipeline.

## Dependencies

- All other specs (this is the wrapper that ships everything).
- GitHub repository access.
- Hugging Face Space with persistent storage enabled.
- GitHub Actions Secrets: `HF_TOKEN`.
- HF Space Secrets: `GROQ_API_KEY`, `ELEVENLABS_API_KEY`.

## Acceptance Criteria

- [x] The GitHub repo contains the expected directory structure.
- [x] Pushing to `main` triggers the GitHub Actions workflow.
- [ ] The workflow successfully deploys the app to the HF Space.
- [ ] The deployed app starts without errors.
- [x] Runtime secrets (`GROQ_API_KEY`, `ELEVENLABS_API_KEY`) are available
      to the app via environment variables.
- [x] No secrets are committed to the repository.
- [x] `requirements.txt` lists all dependencies with pinned versions.
- [ ] A fresh clone + deploy produces a working application.

## Open Questions

_None._
