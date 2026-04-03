"""Localized notification templates for booking confirmations, reschedules, and reminders (RU/EN/KK per ТЗ п.6.6)."""

CONFIRMATION_TEMPLATES: dict[str, str] = {
    "ru": (
        "Здравствуйте!\n\n"
        "Ваша запись подтверждена.\n\n"
        "Услуга: {service}\n"
        "Врач: {doctor}\n"
        "Филиал: {branch}\n"
        "Дата и время: {datetime}\n\n"
        "Ждём вас!"
    ),
    "en": (
        "Hello!\n\n"
        "Your appointment is confirmed.\n\n"
        "Service: {service}\n"
        "Doctor: {doctor}\n"
        "Branch: {branch}\n"
        "Date & time: {datetime}\n\n"
        "See you then!"
    ),
    "kk": (
        "Сәлеметсіз бе!\n\n"
        "Сіздің жазылуыңыз расталды.\n\n"
        "Қызмет: {service}\n"
        "Дәрігер: {doctor}\n"
        "Филиал: {branch}\n"
        "Күні мен уақыты: {datetime}\n\n"
        "Сізді күтеміз!"
    ),
}

RESCHEDULE_TEMPLATES: dict[str, str] = {
    "ru": (
        "Здравствуйте!\n\n"
        "Ваша запись перенесена.\n\n"
        "Услуга: {service}\n"
        "Врач: {doctor}\n"
        "Филиал: {branch}\n"
        "Новые дата и время: {datetime}\n\n"
        "Ждём вас!"
    ),
    "en": (
        "Hello!\n\n"
        "Your appointment has been rescheduled.\n\n"
        "Service: {service}\n"
        "Doctor: {doctor}\n"
        "Branch: {branch}\n"
        "New date & time: {datetime}\n\n"
        "See you then!"
    ),
    "kk": (
        "Сәлеметсіз бе!\n\n"
        "Сіздің жазылуыңыз ауыстырылды.\n\n"
        "Қызмет: {service}\n"
        "Дәрігер: {doctor}\n"
        "Филиал: {branch}\n"
        "Жаңа күні мен уақыты: {datetime}\n\n"
        "Сізді күтеміз!"
    ),
}

CANCELLATION_TEMPLATES: dict[str, str] = {
    "ru": (
        "Здравствуйте!\n\n"
        "Ваша запись отменена.\n\n"
        "Услуга: {service}\n"
        "Врач: {doctor}\n"
        "Филиал: {branch}\n"
        "Дата и время: {datetime}\n\n"
        "Причина отмены: {reason}\n\n"
        "Если хотите, мы поможем подобрать новое время."
    ),
    "en": (
        "Hello!\n\n"
        "Your appointment has been cancelled.\n\n"
        "Service: {service}\n"
        "Doctor: {doctor}\n"
        "Branch: {branch}\n"
        "Date & time: {datetime}\n\n"
        "Cancellation reason: {reason}\n\n"
        "If you'd like, we can help you find a new slot."
    ),
    "kk": (
        "Сәлеметсіз бе!\n\n"
        "Сіздің жазылуыңыз жойылды.\n\n"
        "Қызмет: {service}\n"
        "Дәрігер: {doctor}\n"
        "Филиал: {branch}\n"
        "Күні мен уақыты: {datetime}\n\n"
        "Бас тарту себебі: {reason}\n\n"
        "Қаласаңыз, жаңа уақытты таңдауға көмектесеміз."
    ),
}

REMINDER_TEMPLATES: dict[str, str] = {
    "ru": "Напоминаем: ваш приём назначен на {datetime}. Врач: {doctor}, филиал: {branch}. Ждём вас!",
    "en": "Reminder: your appointment is scheduled for {datetime}. Doctor: {doctor}, branch: {branch}. See you there!",
    "kk": "Еске салу: сіздің қабылдауыңыз {datetime} күніне белгіленген. Дәрігер: {doctor}, филиал: {branch}. Сізді күтеміз!",
}

SUBJECT_TEMPLATES: dict[str, dict[str, str]] = {
    "confirmation": {
        "ru": "Подтверждение записи",
        "en": "Appointment Confirmation",
        "kk": "Жазылуды растау",
    },
    "reschedule": {
        "ru": "Перенос записи",
        "en": "Appointment Rescheduled",
        "kk": "Жазылу ауыстырылды",
    },
    "reminder": {
        "ru": "Напоминание о приёме",
        "en": "Appointment Reminder",
        "kk": "Қабылдау туралы еске салу",
    },
    "cancellation": {
        "ru": "Отмена записи",
        "en": "Appointment Cancelled",
        "kk": "Жазылу жойылды",
    },
}

DEFAULT_LANGUAGE = "ru"


def _resolve_lang(language: str | None) -> str:
    lang = (language or "").strip().lower()
    if lang in ("ru", "en", "kk", "kz"):
        return "kk" if lang == "kz" else lang
    return DEFAULT_LANGUAGE


def get_confirmation_body(
    language: str | None, *, service: str, doctor: str, branch: str, datetime_str: str
) -> str:
    lang = _resolve_lang(language)
    tpl = CONFIRMATION_TEMPLATES.get(lang, CONFIRMATION_TEMPLATES[DEFAULT_LANGUAGE])
    return tpl.format(service=service, doctor=doctor, branch=branch, datetime=datetime_str)


def get_reschedule_body(
    language: str | None, *, service: str, doctor: str, branch: str, datetime_str: str
) -> str:
    lang = _resolve_lang(language)
    tpl = RESCHEDULE_TEMPLATES.get(lang, RESCHEDULE_TEMPLATES[DEFAULT_LANGUAGE])
    return tpl.format(service=service, doctor=doctor, branch=branch, datetime=datetime_str)


def get_reminder_body(
    language: str | None, *, doctor: str, branch: str, datetime_str: str
) -> str:
    lang = _resolve_lang(language)
    tpl = REMINDER_TEMPLATES.get(lang, REMINDER_TEMPLATES[DEFAULT_LANGUAGE])
    return tpl.format(doctor=doctor, branch=branch, datetime=datetime_str)


def get_cancellation_body(
    language: str | None, *, service: str, doctor: str, branch: str, datetime_str: str, reason: str
) -> str:
    lang = _resolve_lang(language)
    tpl = CANCELLATION_TEMPLATES.get(lang, CANCELLATION_TEMPLATES[DEFAULT_LANGUAGE])
    return tpl.format(
        service=service,
        doctor=doctor,
        branch=branch,
        datetime=datetime_str,
        reason=(reason or "—"),
    )


def get_subject(message_type: str, language: str | None) -> str:
    lang = _resolve_lang(language)
    return SUBJECT_TEMPLATES.get(message_type, {}).get(lang, SUBJECT_TEMPLATES.get(message_type, {}).get(DEFAULT_LANGUAGE, "DentalFlow"))
