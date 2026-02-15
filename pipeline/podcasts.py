"""
Podcast artifact generation (spec 08).

Generates a podcast script and synthesizes audio via ElevenLabs TTS.
"""

import os
import uuid
from datetime import datetime, timezone

import requests
from langchain_core.messages import HumanMessage, SystemMessage

from pipeline._retrieval import retrieve_context
from storage.service import StorageService

_SYSTEM_PROMPT = """You are a podcast host who explains complex topics in an engaging, \
conversational way. Using ONLY the provided source material, write a podcast script.

Guidelines:
- Write in a natural, spoken style (as if talking to a listener)
- Cover the key topics and interesting points from the sources
- Keep it concise — aim for about 500-800 words (roughly 3-5 minutes of speaking)
- Use transitions between topics
- Do NOT include stage directions or speaker labels — write it as a continuous monologue

Source material:
---
{context}
---"""


def _text_to_speech(text: str) -> bytes:
    """Send text to ElevenLabs TTS API and return MP3 bytes."""
    api_key = os.environ.get("ELEVENLABS_API_KEY", "")
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }
    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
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

        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:6]
        script_filename = f"{ts}_{uid}_podcast.md"
        audio_filename = f"{ts}_{uid}_podcast.mp3"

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
