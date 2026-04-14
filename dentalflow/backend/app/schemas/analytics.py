from uuid import UUID

from pydantic import BaseModel


class DashboardResponse(BaseModel):
    total_leads: int
    total_appointments: int
    lead_to_appointment_conversion: float
    appointment_confirmation_rate: float
    no_show_rate: float
    avg_first_response_time_seconds: float | None
    lost_lead_rate: float
    slot_offer_to_confirm_rate: float | None = None
    ai_containment_rate: float | None = None
    # Visits marked completed in period (analytics event), branch-scoped like other appointment metrics.
    appointments_completed: int = 0
    # No-show events in period (same scope as appointments_completed).
    appointments_no_show: int = 0
    # Among outcomes where staff chose completed vs no-show only; null if none.
    visit_outcome_rate: float | None = None


class AnalyticsEventCreate(BaseModel):
    event_type: str
    entity_type: str | None = None
    entity_id: UUID | None = None
    payload: dict | None = None
