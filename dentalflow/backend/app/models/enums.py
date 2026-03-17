import enum


class UserRole(str, enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    SENIOR_ADMIN = "senior_admin"
    DOCTOR = "doctor"
    SUPERADMIN = "superadmin"


class ConversationStatus(str, enum.Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_CLIENT = "waiting_for_client"
    WAITING_FOR_ADMIN = "waiting_for_admin"
    SCHEDULED = "scheduled"
    CLOSED = "closed"
    LOST = "lost"
    ESCALATED = "escalated"


class MessageSenderType(str, enum.Enum):
    CLIENT = "client"
    AI = "ai"
    HUMAN = "human"


class AppointmentStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class ReminderType(str, enum.Enum):
    CONFIRMATION = "confirmation"
    REMINDER = "reminder"
    FOLLOW_UP = "follow_up"
    CANCELLATION = "cancellation"
    RESCHEDULE = "reschedule"


class ReminderStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AutomationScenarioType(str, enum.Enum):
    NOT_BOOKED = "not_booked"
    SLOTS_OFFERED_NOT_CONFIRMED = "slots_offered_not_confirmed"
    NO_REPLY_AFTER_QUESTION = "no_reply_after_question"
    APPOINTMENT_CANCELLED = "appointment_cancelled"
    POST_VISIT_NO_REBOOK = "post_visit_no_rebook"


class TenantPlan(str, enum.Enum):
    BASIC = "basic"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class ClientStatus(str, enum.Enum):
    LEAD = "lead"
    PATIENT = "patient"
    INACTIVE = "inactive"


class BookingSessionStatus(str, enum.Enum):
    DRAFT = "draft"
    SLOTS_OFFERED = "slots_offered"
    SLOT_SELECTED = "slot_selected"
    APPOINTMENT_CREATED = "appointment_created"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class BookingOfferedBy(str, enum.Enum):
    AI = "ai"
    HUMAN = "human"


class LostLeadReason(str, enum.Enum):
    NO_REPLY = "no_reply"
    NO_SLOTS_FIT = "no_slots_fit"
    PRICING_OBJECTION = "pricing_objection"
    WANTS_HUMAN = "wants_human"
    WRONG_CLINIC = "wrong_clinic"
    DUPLICATE = "duplicate"
    SPAM = "spam"
    OTHER = "other"
