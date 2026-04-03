from app.core.database import Base
from .tenant import Tenant, Clinic, Branch, Doctor, Service, WorkingHours, Holiday, DoctorBranch
from .user import User, Role
from .client import Client, Tag, ClientTag
from .conversation import Conversation, Message
from .scheduling import Appointment, Schedule
from .notification import Reminder
from .automation import Automation, AutomationRun
from .ai_models import AIRun, AISummary
from .analytics import AnalyticsEvent
from .integration import Integration
from .integration_job import IntegrationJob
from .dead_letter_job import DeadLetterJob
from .integration_raw_event import IntegrationRawEvent
from .audit import AuditLog
from .knowledge_base import KnowledgeBaseItem
from .booking_session import BookingSession, BookingSessionSlot

__all__ = [
    "Base",
    "Tenant",
    "Clinic",
    "Branch",
    "Doctor",
    "Service",
    "WorkingHours",
    "Holiday",
    "DoctorBranch",
    "User",
    "Role",
    "Client",
    "Tag",
    "ClientTag",
    "Conversation",
    "Message",
    "Appointment",
    "Schedule",
    "Reminder",
    "Automation",
    "AutomationRun",
    "AIRun",
    "AISummary",
    "AnalyticsEvent",
    "Integration",
    "IntegrationJob",
    "DeadLetterJob",
    "IntegrationRawEvent",
    "AuditLog",
    "KnowledgeBaseItem",
    "BookingSession",
    "BookingSessionSlot",
]
