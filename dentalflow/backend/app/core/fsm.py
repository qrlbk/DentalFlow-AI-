"""State machine helpers: allowed transitions for Conversation, Appointment, BookingSession."""
from app.models.enums import (
    ConversationStatus,
    AppointmentStatus,
    BookingSessionStatus,
)

CONVERSATION_TRANSITIONS: dict[ConversationStatus, set[ConversationStatus]] = {
    ConversationStatus.NEW: {
        ConversationStatus.IN_PROGRESS,
        ConversationStatus.ESCALATED,
        ConversationStatus.SCHEDULED,
        ConversationStatus.WAITING_FOR_CLIENT,
        ConversationStatus.CLOSED,
        ConversationStatus.LOST,
    },
    ConversationStatus.IN_PROGRESS: {
        ConversationStatus.WAITING_FOR_CLIENT,
        ConversationStatus.WAITING_FOR_ADMIN,
        ConversationStatus.SCHEDULED,
        ConversationStatus.CLOSED,
        ConversationStatus.LOST,
        ConversationStatus.ESCALATED,
    },
    ConversationStatus.WAITING_FOR_CLIENT: {
        ConversationStatus.IN_PROGRESS,
        ConversationStatus.SCHEDULED,
        ConversationStatus.CLOSED,
        ConversationStatus.LOST,
    },
    ConversationStatus.WAITING_FOR_ADMIN: {
        ConversationStatus.IN_PROGRESS,
        ConversationStatus.CLOSED,
        ConversationStatus.LOST,
    },
    ConversationStatus.SCHEDULED: {ConversationStatus.IN_PROGRESS, ConversationStatus.CLOSED, ConversationStatus.LOST},
    ConversationStatus.CLOSED: set(),
    ConversationStatus.LOST: set(),
    ConversationStatus.ESCALATED: {
        ConversationStatus.IN_PROGRESS,
        ConversationStatus.WAITING_FOR_CLIENT,
        ConversationStatus.SCHEDULED,
        ConversationStatus.CLOSED,
        ConversationStatus.LOST,
    },
}


def can_transition_conversation(from_status: ConversationStatus, to_status: ConversationStatus) -> bool:
    return to_status in CONVERSATION_TRANSITIONS.get(from_status, set())
