"""WhatsApp Cloud API webhook payload parsing (Meta Graph API v18+)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class WAInboundMessage:
    wa_message_id: str
    from_phone: str
    sender_name: str | None
    timestamp: str
    message_type: str
    text_body: str | None
    phone_number_id: str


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
