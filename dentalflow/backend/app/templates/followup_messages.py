"""Localized follow-up message templates by client language (ru, en, kz)."""
from app.models.enums import AutomationScenarioType

FOLLOWUP_TEMPLATES: dict[str, dict[AutomationScenarioType, str]] = {
    "ru": {
        AutomationScenarioType.APPOINTMENT_CANCELLED: "Ваша запись была отменена. Хотите перенести визит или записаться заново? Мы всегда рады помочь.",
        AutomationScenarioType.SLOTS_OFFERED_NOT_CONFIRMED: "Мы недавно отправили вам доступные слоты. Хотите подтвердить один из них или посмотреть другие варианты?",
        AutomationScenarioType.NOT_BOOKED: "Вы начали диалог с нами. Есть вопросы или хотите записаться на приём?",
        AutomationScenarioType.POST_VISIT_NO_REBOOK: "Прошло время с вашего последнего визита. Пора на профилактический осмотр? Будем рады видеть вас снова.",
        AutomationScenarioType.NO_REPLY_AFTER_QUESTION: "Здравствуйте! Вы недавно общались с нами. Есть вопросы или хотите записаться на приём?",
    },
    "en": {
        AutomationScenarioType.APPOINTMENT_CANCELLED: "Your appointment was cancelled. Would you like to reschedule or book a new visit? We're here to help.",
        AutomationScenarioType.SLOTS_OFFERED_NOT_CONFIRMED: "We sent you some available time slots recently. Would you like to confirm one or see other options?",
        AutomationScenarioType.NOT_BOOKED: "You started a conversation with us. Do you have any questions or would you like to book an appointment?",
        AutomationScenarioType.POST_VISIT_NO_REBOOK: "It's been a while since your last visit. Time for a check-up? We'd be happy to see you again.",
        AutomationScenarioType.NO_REPLY_AFTER_QUESTION: "Hello! You had a conversation with us recently. Do you have any questions or would you like to book an appointment?",
    },
    "kz": {
        AutomationScenarioType.APPOINTMENT_CANCELLED: "Сіздің жазылуыңыз болдырылмады. Жазылуды қайта жоспарлағыңыз келе ме немесе жаңа визитке жазылғыңыз келе ме? Біз көмектесуге дайынбыз.",
        AutomationScenarioType.SLOTS_OFFERED_NOT_CONFIRMED: "Біз сізге жақында бос уақыт слоттарын жібердік. Біреуін растағыңыз келе ме немесе басқа нұсқаларды көруді қалайсыз ба?",
        AutomationScenarioType.NOT_BOOKED: "Сіз бізбен сөйлесу бастадыңыз. Сұрақтарыңыз бар ма немесе жазылғыңыз келе ме?",
        AutomationScenarioType.POST_VISIT_NO_REBOOK: "Соңғы визитіңізден бері айтарлықтай уақыт өтті. Профилактикалық тексеруге кезек пе? Сізді қайта көруге қуанышты боламыз.",
        AutomationScenarioType.NO_REPLY_AFTER_QUESTION: "Сәлеметсіз бе! Сіз жақында бізбен сөйлестіңіз. Сұрақтарыңыз бар ма немесе жазылғыңыз келе ме?",
    },
}

DEFAULT_LANGUAGE = "en"


def get_followup_body(scenario_type: AutomationScenarioType, language: str | None = None) -> str:
    """Return localized follow-up body for the scenario. Falls back to 'en' if language not in ru/en/kz."""
    lang = (language or "").strip().lower() if language else DEFAULT_LANGUAGE
    if lang not in FOLLOWUP_TEMPLATES:
        lang = DEFAULT_LANGUAGE
    return FOLLOWUP_TEMPLATES[lang].get(
        scenario_type,
        FOLLOWUP_TEMPLATES[DEFAULT_LANGUAGE].get(
            scenario_type,
            "Hello! You had a conversation with us recently. Do you have any questions or would you like to book an appointment?",
        ),
    )
