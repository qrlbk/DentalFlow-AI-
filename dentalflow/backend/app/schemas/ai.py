from pydantic import BaseModel


class ExtractedEntities(BaseModel):
    name: str | None = None
    phone: str | None = None
    service: str | None = None
    branch: str | None = None
    date: str | None = None
    time: str | None = None
    doctor: str | None = None
    urgency: str | None = None
    source: str | None = None


class AIClassificationResponse(BaseModel):
    intent: str
    confidence: float
    language: str
    extracted_entities: ExtractedEntities | dict
    suggested_response: str | None = None
    escalation_required: bool
    escalation_reason: str | None = None
    next_action: str | None = None


class AISummaryResponse(BaseModel):
    summary_text: str
