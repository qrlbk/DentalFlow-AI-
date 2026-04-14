"""OpenAI speech-to-text (multipart /v1/audio/transcriptions)."""
from __future__ import annotations

import logging
from typing import Final

import httpx

from app.core.config import settings

_logger = logging.getLogger(__name__)

_OPENAI_TRANSCRIPTIONS_URL: Final[str] = "https://api.openai.com/v1/audio/transcriptions"

# MIME allowlist (widget + bridge); integration downloads may use vendor-specific types.
_ALLOWED_AUDIO_MIMES: frozenset[str] = frozenset(
    {
        "audio/webm",
        "audio/ogg",
        "audio/opus",
        "audio/mpeg",
        "audio/mp3",
        "audio/wav",
        "audio/x-wav",
        "audio/mp4",
        "audio/m4a",
        "audio/aac",
        "audio/oga",
    }
)


def normalize_mime(mime_type: str | None, filename: str) -> str:
    raw = (mime_type or "").split(";")[0].strip().lower()
    if raw in _ALLOWED_AUDIO_MIMES:
        return raw
    fn = (filename or "").lower()
    if fn.endswith(".webm"):
        return "audio/webm"
    if fn.endswith(".ogg") or fn.endswith(".oga") or fn.endswith(".opus"):
        return "audio/ogg"
    if fn.endswith(".mp3") or fn.endswith(".mpeg"):
        return "audio/mpeg"
    if fn.endswith(".wav"):
        return "audio/wav"
    if fn.endswith(".m4a") or fn.endswith(".mp4"):
        return "audio/mp4"
    return raw or "application/octet-stream"


def assert_allowed_audio(mime_type: str | None, filename: str) -> str:
    mime = normalize_mime(mime_type, filename)
    if mime not in _ALLOWED_AUDIO_MIMES:
        raise ValueError(f"unsupported_audio_mime:{mime or 'unknown'}")
    return mime


def normalize_language_hint(language: str | None) -> str | None:
    if not language:
        return None
    s = language.strip().lower().replace("_", "-")
    if len(s) >= 2 and s[:2].isalpha():
        return s[:2]
    return None


async def transcribe_audio(
    file_bytes: bytes,
    filename: str,
    mime_type: str | None,
    language_hint: str | None = None,
) -> str:
    api_key = (settings.openai_api_key or "").strip()
    if not api_key:
        raise ValueError("openai_api_key_not_configured")

    max_bytes = int(settings.transcription_max_bytes)
    if len(file_bytes) > max_bytes:
        raise ValueError(f"audio_too_large:{len(file_bytes)}")

    mime = assert_allowed_audio(mime_type, filename)
    model = (settings.transcription_model or "gpt-4o-mini-transcribe").strip()
    timeout = float(settings.transcription_timeout_seconds)
    lang = normalize_language_hint(language_hint)

    data: dict[str, str] = {"model": model, "response_format": "json"}
    if lang:
        data["language"] = lang

    files = {"file": (filename or "audio.webm", file_bytes, mime)}

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            _OPENAI_TRANSCRIPTIONS_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            data=data,
            files=files,
        )

    if resp.status_code >= 400:
        detail = resp.text[:500] if resp.text else resp.reason_phrase
        _logger.warning("OpenAI transcription failed status=%s body=%s", resp.status_code, detail)
        raise ValueError(f"transcription_provider_error:{resp.status_code}")

    body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    text = (body.get("text") or "").strip() if isinstance(body, dict) else ""
    if not text and resp.text:
        text = resp.text.strip()
    return text
