"""Unified AI inbound message pipeline for all channels (widget, email, WhatsApp).

Runs classification, guardrails, records AI run, emits ТЗ-mandated events,
and handles escalation. Channels call this after creating the message.
"""
import logging
import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.enums import ConversationStatus
from app.modules.ai.service import classify_message, generate_summary, record_ai_run
from app.modules.ai.guardrails import apply_guardrails
from app.modules.ai.context import build_ai_context
from app.modules.analytics.service import emit_event

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"


async def run_inbound_pipeline(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conversation: Conversation,
    message_text: str,
) -> dict:
    """Classify an inbound message, apply guardrails, record results, emit events, and escalate if needed.

    Returns a dict with classification results and actions taken.
    """
    tenant_context = await build_ai_context(db, tenant_id, include_catalog=True, include_kb=True, kb_limit=10)

    t0 = time.perf_counter()
    classification = await classify_message(message_text, tenant_context=tenant_context or None)
    classification = apply_guardrails(classification)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    output = classification.model_dump() if hasattr(classification, "model_dump") else {}

    await record_ai_run(
        db,
        tenant_id=tenant_id,
        conversation_id=conversation.id,
        task_type="classify",
        input_payload={"text": message_text, "prompt_version": PROMPT_VERSION},
        output_payload=output,
        confidence_score=classification.confidence,
        escalated_to_human=classification.escalation_required,
        latency_ms=latency_ms,
    )

    await emit_event(
        db, tenant_id, "ai_classification_completed", "conversation", conversation.id,
        {"intent": classification.intent, "confidence": classification.confidence},
    )

    if classification.suggested_response:
        await emit_event(
            db, tenant_id, "ai_reply_suggested", "conversation", conversation.id,
            {"suggested_response": classification.suggested_response[:200]},
        )

    escalated = False
    if classification.escalation_required:
        conversation.status = ConversationStatus.ESCALATED
        await db.flush()
        escalated = True
        await emit_event(db, tenant_id, "conversation_escalated", "conversation", conversation.id, None)

    return {
        "intent": classification.intent,
        "confidence": classification.confidence,
        "language": classification.language,
        "escalated": escalated,
        "suggested_response": classification.suggested_response,
        "escalation_reason": classification.escalation_reason,
        "next_action": classification.next_action,
    }


async def run_summary_pipeline(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    conversation: Conversation,
    messages_for_summary: list[dict],
) -> str:
    """Generate and record AI summary for a conversation. Returns summary text."""
    t0 = time.perf_counter()
    summary = await generate_summary(messages_for_summary)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    await record_ai_run(
        db,
        tenant_id=tenant_id,
        conversation_id=conversation.id,
        task_type="summary",
        input_payload={"message_count": len(messages_for_summary), "prompt_version": PROMPT_VERSION},
        output_payload={"summary": summary},
        latency_ms=latency_ms,
    )

    await emit_event(
        db, tenant_id, "ai_summary_created", "conversation", conversation.id, None,
    )

    return summary
