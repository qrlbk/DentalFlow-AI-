"""
Celery tasks for AI: classification, summary, suggested reply.
Use sync httpx to call OpenAI (workers run in sync context).
"""
import json
import uuid

import httpx

from app.core.config import settings
from app.workers.celery_app import celery_app

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"

CLASSIFY_SYSTEM = """You are a classifier for a dental clinic chatbot. Classify the visitor message and extract entities.
Respond with a single JSON object with these exact keys:
- intent: one of "booking_request", "price_question", "doctor_question", "branch_question", "reschedule_request", "cancellation_request", "urgent_pain", "complaint", "repeat_contact", "unknown"
- confidence: float 0-1
- language: "ru" or "en" or "other"
- extracted_entities: object with optional keys: name, phone, service, branch, date, time, doctor, urgency (all strings or null)
- suggested_response: string or null
- escalation_required: boolean
- escalation_reason: string or null
- next_action: string or null"""


def _call_openai_sync(messages: list[dict], response_format: dict | None = None) -> str | None:
    if not settings.openai_api_key:
        return None
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "max_tokens": 1024,
    }
    if response_format:
        payload["response_format"] = response_format
    try:
        with httpx.Client(timeout=30.0) as client:
            r = client.post(
                OPENAI_CHAT_URL,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            r.raise_for_status()
            data = r.json()
            return (data.get("choices") or [{}])[0].get("message", {}).get("content")
    except Exception:
        return None


@celery_app.task
def run_ai_classification(conversation_id: str, message_text: str, tenant_id: str):
    """Call OpenAI to classify message. Returns classification dict. Caller may persist to ai_runs."""
    content = _call_openai_sync(
        [
            {"role": "system", "content": CLASSIFY_SYSTEM},
            {"role": "user", "content": message_text},
        ],
        response_format={"type": "json_object"},
    )
    if not content:
        return {"intent": "unknown", "confidence": 0.0, "escalation_required": True}
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"intent": "unknown", "confidence": 0.0, "escalation_required": True}


@celery_app.task
def run_ai_summary(conversation_id: str, tenant_id: str, messages_json: str):
    """Summarize conversation. messages_json is list of {role/sender_type, content/text}."""
    try:
        messages = json.loads(messages_json)
    except (json.JSONDecodeError, TypeError):
        return {"summary": "Summary placeholder."}
    conv = "\n".join(
        f"{m.get('role', m.get('sender_type', 'user'))}: {m.get('content', m.get('text', ''))}"
        for m in messages
    )
    content = _call_openai_sync([
        {"role": "system", "content": "Summarize this conversation in 2-3 sentences. Focus on client request and outcome."},
        {"role": "user", "content": conv},
    ])
    return {"summary": content.strip() if content else "Summary placeholder."}


@celery_app.task
def run_ai_suggested_reply(conversation_id: str, tenant_id: str, conversation_context: str, clinic_context: str = ""):
    """Generate suggested reply for operator."""
    sys_content = "You are a helpful dental clinic assistant. Suggest a short, professional reply to the client in the same language."
    if clinic_context:
        sys_content += f"\n\nClinic context: {clinic_context}"
    content = _call_openai_sync([
        {"role": "system", "content": sys_content},
        {"role": "user", "content": conversation_context},
    ])
    return {"suggested_response": content.strip() if content else None}
