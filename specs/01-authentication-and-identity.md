# 01 — Authentication & Identity

> Users authenticate via Hugging Face OAuth; their HF username becomes the
> identity key for all data isolation.

## Status

Implemented — storage layer (spec 03) + UI login flow (spec 09).

## Overview

The application runs on Hugging Face Spaces and uses HF's built-in OAuth
mechanism to identify users. There is no custom user database — the HF
username returned by the OAuth flow is the sole identity, and it maps directly
to a user's data directory on disk.

## Requirements

1. **MUST** use Hugging Face OAuth as the only authentication method.
2. **MUST** obtain the authenticated user's HF username after login.
3. **MUST** gate all notebook operations behind a valid login session — an
   unauthenticated visitor sees only a login prompt.
4. **MUST** create the user's data directory (`/data/users/<hf_username>/`)
   on first login if it does not exist.
5. **SHOULD** display the logged-in username somewhere in the UI header.
6. **MAY** store a minimal user profile (display name, avatar URL) if
   provided by the OAuth payload, but this is not required for MVP.

## Technical Design

### Login Flow

```
User visits Space
  → Gradio renders login button (gr.LoginButton)
  → User authenticates with HF
  → HF redirects back with OAuth token
  → App reads token via gr.OAuthProfile
  → Extract `username` field
  → Ensure /data/users/<username>/ exists (call storage service)
  → Render the main app UI
```

### Key Components

| Component               | Responsibility                          |
| ----------------------- | --------------------------------------- |
| `gr.LoginButton`        | Triggers HF OAuth flow                  |
| `gr.OAuthProfile`       | Provides user info to Gradio callbacks  |
| Storage service (spec 03)| Creates user directory on first login  |

### Session Handling

Gradio manages the session via HF OAuth cookies. The app does not need to
implement its own session store. Each Gradio callback that requires auth
should accept `profile: gr.OAuthProfile` and extract `profile.username`.

## Data Model

No dedicated data model — the username string is the only identity artifact.
It is used as a path component:

```
/data/users/<hf_username>/
```

See spec 02 for the full on-disk layout.

## API / Interface

```python
def get_current_username(profile: gr.OAuthProfile) -> str:
    """Return the HF username from the OAuth profile, or raise if not logged in."""

def ensure_user_directory(username: str) -> Path:
    """Create /data/users/<username>/ if it doesn't exist. Return the path."""
```

## Dependencies

- Hugging Face Spaces runtime (provides OAuth infrastructure)
- Gradio 5.x (provides `gr.LoginButton`, `gr.OAuthProfile`)
- Spec 03 (storage service) for directory creation

## Acceptance Criteria

- [x] Visiting the app without auth shows only a login button.
- [x] After HF OAuth login, the username is available in callbacks.
- [x] The user's data directory is created on first login.
- [x] A second login reuses the existing directory (no data loss).
- [x] The logged-in username is visible in the UI.

## Open Questions

_None._
