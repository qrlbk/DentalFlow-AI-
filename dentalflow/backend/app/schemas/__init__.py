from .common import Paginated, Token, TokenPayload
from .auth import LoginRequest, RegisterClinicRequest, ForgotPasswordRequest, UserResponse
from .tenant import (
    TenantResponse,
    ClinicCreate,
    ClinicResponse,
    BranchCreate,
    BranchResponse,
    DoctorCreate,
    DoctorResponse,
    ServiceCreate,
    ServiceResponse,
    WorkingHoursCreate,
    HolidayCreate,
)
from .client import ClientCreate, ClientUpdate, ClientResponse, TagCreate, TagResponse
from .conversation import (
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    ConversationStatusUpdate,
)
from .scheduling import (
    AppointmentCreate,
    AppointmentReschedule,
    AppointmentUpdate,
    AppointmentResponse,
    SlotResponse,
)
from .notification import ReminderCreate, ReminderResponse
from .automation import AutomationCreate, AutomationResponse, AutomationRunResponse
from .ai import AIClassificationResponse, AISummaryResponse
from .analytics import DashboardResponse, AnalyticsEventCreate
from .integration import IntegrationCreate, IntegrationResponse

__all__ = [
    "Paginated",
    "Token",
    "TokenPayload",
    "LoginRequest",
    "RegisterClinicRequest",
    "ForgotPasswordRequest",
    "UserResponse",
    "TenantResponse",
    "ClinicCreate",
    "ClinicResponse",
    "BranchCreate",
    "BranchResponse",
    "DoctorCreate",
    "DoctorResponse",
    "ServiceCreate",
    "ServiceResponse",
    "WorkingHoursCreate",
    "HolidayCreate",
    "ClientCreate",
    "ClientUpdate",
    "ClientResponse",
    "TagCreate",
    "TagResponse",
    "ConversationResponse",
    "MessageCreate",
    "MessageResponse",
    "ConversationStatusUpdate",
    "AppointmentCreate",
    "AppointmentReschedule",
    "AppointmentUpdate",
    "AppointmentResponse",
    "SlotResponse",
    "ReminderCreate",
    "ReminderResponse",
    "AutomationCreate",
    "AutomationResponse",
    "AutomationRunResponse",
    "AIClassificationResponse",
    "AISummaryResponse",
    "DashboardResponse",
    "AnalyticsEventCreate",
    "IntegrationCreate",
    "IntegrationResponse",
]
