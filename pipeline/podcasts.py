"""
Podcast artifact generation (spec 08).

Generates a podcast script and synthesizes audio via OpenAI TTS.
"""

import os
import re

import requests
from langchain_core.messages import HumanMessage, SystemMessage

from pipeline._retrieval import retrieve_context
from storage.service import StorageService

_SYSTEM_PROMPT = """You are a podcast host who explains complex topics in an engaging, \
conversational way. Using ONLY the provided source material, write a podcast script.

Guidelines:
- Write in a natural, spoken style (as if talking to a listener)
- Cover the key topics and interesting points from the sources
- Keep it concise — aim for about 300-450 words (roughly 2-3 minutes of speaking)
- Use transitions between topics
- Do NOT include stage directions or speaker labels — write it as a continuous monologue

Source material:
---
{context}
---"""

_OPENAI_TTS_MAX_INPUT_CHARS = 4096


def _text_to_speech(text: str) -> bytes:
    """Send text to OpenAI TTS API and return MP3 bytes."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip().strip("\"'")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY environment variable is not set. "
            "Add it as a secret in your HF Space Settings."
        )
    if len(text) > _OPENAI_TTS_MAX_INPUT_CHARS:
        raise RuntimeError(
            "Script is too long for OpenAI TTS input limit (4096 chars). "
            "Try shortening the transcript prompt target."
        )

    model = os.environ.get("OPENAI_TTS_MODEL", "gpt-4o-mini-tts").strip().strip("\"'")
    voice = os.environ.get("OPENAI_TTS_VOICE", "alloy").strip().strip("\"'")
    speed_raw = os.environ.get("OPENAI_TTS_SPEED", "1.0").strip().strip("\"'")
    try:
        speed = float(speed_raw)
    except ValueError as e:
        raise RuntimeError(
            f"Invalid OPENAI_TTS_SPEED value: {speed_raw!r}. Must be numeric."
        ) from e
    instructions = os.environ.get("OPENAI_TTS_INSTRUCTIONS", "").strip()

    url = "https://api.openai.com/v1/audio/speech"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "voice": voice,
        "input": text,
        "response_format": "mp3",
        "speed": speed,
    }
    if instructions:
        payload["instructions"] = instructions

    response = requests.post(url, json=payload, headers=headers, timeout=120)
    if not response.ok:
        raise RuntimeError(
            f"OpenAI TTS API {response.status_code}: {response.text}"
        )
    return response.content


def generate_podcast(
    username: str,
    notebook_id: str,
    storage: StorageService,
    embedding_model,
    llm,
) -> dict:
    """
    Generate a podcast script and audio from the notebook's sources.
    Returns {
        "status": "ok" | "partial" | "error",
        "script_filename": "..." | None,
        "audio_filename": "..." | None,
        "message": "..." (if error/partial),
    }
    """
    try:
        context, has_sources = retrieve_context(
            username, notebook_id, storage, embedding_model,
        )
        if not has_sources:
            return {
                "status": "error",
                "script_filename": None,
                "audio_filename": None,
                "message": "No sources in this notebook.",
            }

        # Generate script
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content="Write the podcast script now."),
        ]
        response = llm.invoke(messages)
        script = response.content

        # Generate sequential filenames
        existing = storage.list_artifacts(username, notebook_id, "podcasts")
        n = 1
        for f in existing:
            match = re.search(r'podcast_(\d+)_', f)
            if match:
                n = max(n, int(match.group(1)) + 1)
        script_filename = f"podcast_{n}_transcript.md"
        audio_filename = f"podcast_{n}_audio.mp3"

        # Always save the script first
        storage.save_artifact(username, notebook_id, "podcasts", script_filename, script)

        # Try TTS
        try:
            audio_bytes = _text_to_speech(script)
            storage.save_artifact(username, notebook_id, "podcasts", audio_filename, audio_bytes)
            return {
                "status": "ok",
                "script_filename": script_filename,
                "audio_filename": audio_filename,
            }
        except Exception as tts_err:
            return {
                "status": "partial",
                "script_filename": script_filename,
                "audio_filename": None,
                "message": f"TTS error: {tts_err}",
            }

    except Exception as e:
        return {
            "status": "error",
            "script_filename": None,
            "audio_filename": None,
            "message": str(e),
        }
