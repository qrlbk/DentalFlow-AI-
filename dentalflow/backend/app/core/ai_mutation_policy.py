"""Tenant/channel policy for AI reschedule/cancel (no heavy module dependencies)."""

AI_MUTATIONS_OFF = "off"
AI_MUTATIONS_PROPOSE = "propose_and_confirm"
AI_MUTATIONS_SESSION = "session_trusted"
VALID_AI_MUTATIONS = {AI_MUTATIONS_OFF, AI_MUTATIONS_PROPOSE, AI_MUTATIONS_SESSION}


def normalize_ai_mutations_policy(raw: str | None) -> str:
    s = (raw or AI_MUTATIONS_OFF).strip().lower()
    return s if s in VALID_AI_MUTATIONS else AI_MUTATIONS_OFF
