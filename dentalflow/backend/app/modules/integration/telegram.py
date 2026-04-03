from dataclasses import dataclass


@dataclass
class TelegramInboundMessage:
    external_event_id: str
    from_user_id: str
    from_username: str | None
    text: str


def parse_telegram_update(update: dict) -> TelegramInboundMessage | None:
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return None
    text = (msg.get("text") or "").strip()
    if not text:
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
    )

