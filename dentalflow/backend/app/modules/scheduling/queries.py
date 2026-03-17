"""Query layer for scheduling: slot generation, conflict detection, scenario eligibility.
   Routes and widget should use this layer instead of scattering logic."""
from app.modules.scheduling.service import (
    get_available_slots,
    get_appointment,
    list_appointments,
)
from app.modules.tenant.service import (
    get_required_previous_services_for_scenario,
    client_has_service_completed_or_scheduled,
)

__all__ = [
    "get_available_slots",
    "get_appointment",
    "list_appointments",
    "get_required_previous_services_for_scenario",
    "client_has_service_completed_or_scheduled",
]
