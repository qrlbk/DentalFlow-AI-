"""Rule-based guardrails: critical intents never auto-executed; escalation enforced."""
from app.schemas.ai import AIClassificationResponse

# Intents that must never be fulfilled by AI alone (cancel, reschedule, urgent pain, complaint).
CRITICAL_INTENTS = frozenset({
    "cancellation_request",
    "reschedule_request",
    "urgent_pain",
    "complaint",
})

# For critical intents, require escalation regardless of LLM confidence (effectively always escalate)
CRITICAL_INTENT_ESCALATION_THRESHOLD = 1.01

# "unknown" should not auto-escalate unconditionally. Only escalate when confidence is low.
UNKNOWN_INTENT_ESCALATION_THRESHOLD = 0.6


def require_escalation_for_critical(intent: str, confidence: float) -> bool:
    """True if this intent is critical and must go to human (no auto cancel/reschedule/etc)."""
    if intent not in CRITICAL_INTENTS:
        return False
    return confidence < CRITICAL_INTENT_ESCALATION_THRESHOLD


def require_escalation_for_unknown(intent: str, confidence: float) -> bool:
    if intent != "unknown":
        return False
    return confidence < UNKNOWN_INTENT_ESCALATION_THRESHOLD


def apply_guardrails(classification: AIClassificationResponse) -> AIClassificationResponse:
    """
    Apply rule-based guardrails. Critical intents (cancel, reschedule, complaint) always
    require escalation; do not trust confidence for these. Returns a copy with
    escalation_required set to True when guardrails demand it.
    """
    if require_escalation_for_critical(classification.intent, classification.confidence) or require_escalation_for_unknown(
        classification.intent, classification.confidence
    ):
        return AIClassificationResponse(
            intent=classification.intent,
            confidence=classification.confidence,
            language=classification.language,
            extracted_entities=classification.extracted_entities,
            suggested_response=classification.suggested_response,
            escalation_required=True,
            escalation_reason=classification.escalation_reason
            or (
                "Critical action requires human (guardrail)"
                if classification.intent in CRITICAL_INTENTS
                else "Low confidence unknown intent (guardrail)"
            ),
            next_action=classification.next_action,
        )
    return classification
