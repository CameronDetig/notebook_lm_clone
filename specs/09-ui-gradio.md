# 09 — UI (Gradio)

> The Gradio-based user interface that ties all features together into a
> cohesive single-page application on Hugging Face Spaces.

## Status

Implemented — `app.py` + `ui/components.py`.

## Overview

The UI is a Gradio app that provides the full user experience: login,
notebook management, file upload, chat, and artifact generation/download.
It delegates all business logic to the storage service and pipeline layers —
callbacks are thin wrappers that marshal inputs/outputs.

## Requirements

1. **MUST** show a login screen (HF OAuth) for unauthenticated users.
2. **MUST** display the logged-in username in the header.
3. **MUST** provide a notebook selector/manager:
   - List existing notebooks
   - Create a new notebook (with a name)
   - Delete a notebook (with confirmation)
   - Rename a notebook
4. **MUST** provide a file upload area within the active notebook:
   - Accept PDF, PPTX, TXT files
   - Show upload status / progress
   - List already-uploaded sources
5. **MUST** provide a URL input field for single-page URL ingestion.
6. **MUST** provide a chat interface:
   - Message input + send button
   - Chat history displayed as bubbles (user / assistant)
   - Each assistant message has a collapsible "Sources" section showing
     citations
7. **MUST** provide artifact generation buttons:
   - "Generate Report"
   - "Generate Quiz"
   - "Generate Podcast"
8. **MUST** provide artifact listing and download:
   - List previously generated artifacts per type
   - Download buttons for each artifact
   - Audio player for podcast `.mp3` files
9. **MUST** handle errors gracefully — display user-friendly messages for
   failures (ingestion errors, LLM errors, TTS errors).
10. **SHOULD** use Gradio Tabs or Accordion to organize sections without
    overwhelming the user.

## Technical Design

### Page Layout

```
┌─────────────────────────────────────────────────┐
│  Header: App Title  |  Logged in as: <username> │
├──────────┬──────────────────────────────────────┤
│          │                                      │
│ Notebook │   Main Content Area                  │
│ Sidebar  │   (changes based on active tab)      │
│          │                                      │
│ - NB 1   │   ┌─── Tabs ──────────────────────┐  │
│ - NB 2   │   │ Sources │ Chat │ Artifacts    │  │
│ - NB 3   │   └────────────────────────────────┘  │
│          │                                      │
│ [+ New]  │                                      │
│          │                                      │
├──────────┴──────────────────────────────────────┤
│  Footer / Status                                │
└─────────────────────────────────────────────────┘
```

### Tab: Sources

- File upload component (`gr.File`, accept `.pdf`, `.pptx`, `.txt`)
- URL text input + "Ingest URL" button
- Table or list of already-ingested sources with names and types

### Tab: Chat

- `gr.Chatbot` component for message display
- `gr.Textbox` for user input + submit button
- Each assistant message includes a collapsible citation block
  (rendered as Markdown within the message, or a separate accordion)

### Tab: Artifacts

- Three sub-sections (or sub-tabs): Reports, Quizzes, Podcasts
- Each section:
  - "Generate" button
  - List of existing artifacts with download links
  - For podcasts: audio player (`gr.Audio`)

### Callback Pattern

All callbacks follow the same pattern:

```python
def on_some_action(input_value, profile: gr.OAuthProfile):
    username = profile.username
    # Delegate to storage / pipeline layer
    result = some_pipeline_function(username, notebook_id, input_value, ...)
    # Return UI updates
    return result_for_gradio_component
```

### State Management

- **Active notebook ID**: stored in a `gr.State` component.
- **Chat history**: loaded from storage on notebook switch; updated in
  real-time during chat.
- **Notebook list**: refreshed after create/delete/rename operations.

### Notebook Switching

When the user selects a different notebook:
1. Update the `gr.State` with the new notebook ID.
2. Reload the source list for the new notebook.
3. Reload the chat history for the new notebook.
4. Reload the artifact lists for the new notebook.

## Data Model

No new data model — the UI reads/writes through the storage service and
pipeline functions defined in other specs.

## API / Interface

The UI layer does not expose a programmatic API. It defines Gradio callbacks
that wire to the backend:

| User Action         | Backend Call                          |
| ------------------- | ------------------------------------- |
| Login               | `ensure_user_directory(username)`     |
| Create notebook     | `storage.create_notebook(...)`        |
| Delete notebook     | `storage.delete_notebook(...)`        |
| Rename notebook     | `storage.rename_notebook(...)`        |
| Upload file         | `ingest_file(...)`                    |
| Ingest URL          | `ingest_url(...)`                     |
| Send chat message   | `chat(...)`                           |
| Generate report     | `generate_report(...)`                |
| Generate quiz       | `generate_quiz(...)`                  |
| Generate podcast    | `generate_podcast(...)`               |
| Download artifact   | `storage.get_artifact_path(...)`      |

## Dependencies

- Spec 01 (authentication) — login flow.
- Spec 02 (data model) — notebook structure.
- Spec 03 (storage service) — all CRUD operations.
- Spec 04 (ingestion pipeline) — file/URL ingestion.
- Spec 05 (chat) — RAG chat.
- Specs 06, 07, 08 (artifacts) — generation functions.
- Gradio 5.x.

## Acceptance Criteria

- [x] Unauthenticated users see only a login button.
- [x] Authenticated users see the notebook manager and can create, select,
      rename, and delete notebooks.
- [x] Selecting a notebook loads its sources, chat history, and artifacts.
- [x] Files can be uploaded and appear in the source list after ingestion.
- [x] URLs can be ingested via the URL input.
- [x] Chat messages appear as bubbles with citations in a collapsible
      section.
- [x] Each artifact type has a generate button and a list of existing
      artifacts.
- [x] Artifacts are downloadable. Podcast audio is playable inline.
- [x] Errors are shown as user-friendly messages in the UI.

## Open Questions

_None._
