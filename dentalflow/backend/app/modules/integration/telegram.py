from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass
class TelegramInboundMessage:
    external_event_id: str
    from_user_id: str
    from_username: str | None
    text: str
    voice_file_id: str | None = None
    audio_file_id: str | None = None


def parse_telegram_update(update: dict) -> TelegramInboundMessage | None:
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return None
    text = (msg.get("text") or "").strip()
    voice = msg.get("voice") or {}
    audio = msg.get("audio") or {}
    voice_fid = str(voice.get("file_id") or "").strip() or None
    audio_fid = str(audio.get("file_id") or "").strip() or None
    if not text and not voice_fid and not audio_fid:
        return None
    from_obj = msg.get("from") or {}
    from_user_id = str(from_obj.get("id") or "")
    if not from_user_id:
        return None
    external_event_id = str(update.get("update_id") or msg.get("message_id") or "")
    return TelegramInboundMessage(
        external_event_id=external_event_id,
        from_user_id=from_user_id,
        from_username=from_obj.get("username"),
        text=text,
        voice_file_id=voice_fid,
        audio_file_id=audio_fid,
    )


async def download_telegram_file_bytes(bot_token: str, file_id: str) -> tuple[bytes, str]:
    """Download a Telegram file by file_id; returns bytes and a filename hint."""
    token = (bot_token or "").strip()
    fid = (file_id or "").strip()
    if not token or not fid:
        raise ValueError("missing_telegram_file_credentials")
    base = f"https://api.telegram.org/bot{token}"
    async with httpx.AsyncClient(timeout=90.0) as client:
        gr = await client.get(f"{base}/getFile", params={"file_id": fid})
        if gr.status_code >= 400:
            raise ValueError(f"telegram_getfile_failed:{gr.status_code}")
        body = gr.json() if gr.headers.get("content-type", "").startswith("application/json") else {}
        result = (body or {}).get("result") or {}
        path = result.get("file_path")
        if not path:
            raise ValueError("telegram_getfile_missing_path")
        fr = await client.get(f"https://api.telegram.org/file/bot{token}/{path}")
        if fr.status_code >= 400:
            raise ValueError(f"telegram_file_download_failed:{fr.status_code}")
        name = str(path).split("/")[-1] or "telegram_audio.oga"
        return fr.content, name
