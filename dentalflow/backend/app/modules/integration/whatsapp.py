"""WhatsApp Cloud API webhook payload parsing (Meta Graph API v18+)."""
from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass
class WAInboundMessage:
    wa_message_id: str
    from_phone: str
    sender_name: str | None
    timestamp: str
    message_type: str
    text_body: str | None
    phone_number_id: str
    media_id: str | None = None
    media_mime_type: str | None = None


@dataclass
class WAStatusUpdate:
    wa_message_id: str
    status: str  # sent | delivered | read | failed
    timestamp: str
    recipient_id: str
    phone_number_id: str
    error_code: int | None = None
    error_title: str | None = None


def parse_webhook_payload(
    payload: dict,
) -> tuple[list[WAInboundMessage], list[WAStatusUpdate]]:
    """Parse Meta Cloud API webhook body into typed objects."""
    messages: list[WAInboundMessage] = []
    statuses: list[WAStatusUpdate] = []

    if payload.get("object") != "whatsapp_business_account":
        return messages, statuses

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue
            value = change.get("value", {})
            metadata = value.get("metadata", {})
            phone_number_id = metadata.get("phone_number_id", "")

            contacts_map: dict[str, str | None] = {
                c.get("wa_id", ""): c.get("profile", {}).get("name")
                for c in value.get("contacts", [])
            }

            for msg in value.get("messages", []):
                msg_type = msg.get("type", "unknown")
                text_body = _extract_text(msg, msg_type)
                media_id, media_mime = _extract_audio_media(msg, msg_type)
                from_phone = msg.get("from", "")
                messages.append(
                    WAInboundMessage(
                        wa_message_id=msg.get("id", ""),
                        from_phone=from_phone,
                        sender_name=contacts_map.get(from_phone),
                        timestamp=msg.get("timestamp", ""),
                        message_type=msg_type,
                        text_body=text_body,
                        phone_number_id=phone_number_id,
                        media_id=media_id,
                        media_mime_type=media_mime,
                    )
                )

            for st in value.get("statuses", []):
                errors = st.get("errors") or []
                err = errors[0] if errors else {}
                statuses.append(
                    WAStatusUpdate(
                        wa_message_id=st.get("id", ""),
                        status=st.get("status", ""),
                        timestamp=st.get("timestamp", ""),
                        recipient_id=st.get("recipient_id", ""),
                        phone_number_id=phone_number_id,
                        error_code=err.get("code"),
                        error_title=err.get("title"),
                    )
                )

    return messages, statuses


def _extract_text(msg: dict, msg_type: str) -> str | None:
    if msg_type == "text":
        return (msg.get("text") or {}).get("body")
    if msg_type == "interactive":
        interactive = msg.get("interactive", {})
        ir_type = interactive.get("type", "")
        if ir_type == "button_reply":
            return interactive.get("button_reply", {}).get("title")
        if ir_type == "list_reply":
            return interactive.get("list_reply", {}).get("title")
    if msg_type == "button":
        return (msg.get("button") or {}).get("text")
    return None


def _extract_audio_media(msg: dict, msg_type: str) -> tuple[str | None, str | None]:
    """Voice notes and audio attachments expose a Graph `id` for media download."""
    if msg_type == "audio":
        block = msg.get("audio") or {}
    elif msg_type == "voice":
        block = msg.get("voice") or {}
    else:
        return None, None
    if not isinstance(block, dict):
        return None, None
    mid = block.get("id")
    mime = block.get("mime_type")
    if mid:
        return str(mid), str(mime) if mime else None
    return None, None


async def download_whatsapp_cloud_media(access_token: str, media_id: str) -> tuple[bytes, str | None]:
    """
    Resolve media URL via Graph API, then download bytes.
    https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
    """
    token = (access_token or "").strip()
    if not token or not (media_id or "").strip():
        raise ValueError("missing_media_credentials")
    url_meta = f"https://graph.facebook.com/v18.0/{media_id}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.get(url_meta, headers={"Authorization": f"Bearer {token}"})
        if r.status_code >= 400:
            raise ValueError(f"whatsapp_media_meta_failed:{r.status_code}")
        meta = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        download_url = (meta or {}).get("url")
        mime = (meta or {}).get("mime_type")
        if not download_url:
            raise ValueError("whatsapp_media_missing_url")
        r2 = await client.get(str(download_url), headers={"Authorization": f"Bearer {token}"})
        if r2.status_code >= 400:
            raise ValueError(f"whatsapp_media_download_failed:{r2.status_code}")
        return r2.content, str(mime) if mime else None
