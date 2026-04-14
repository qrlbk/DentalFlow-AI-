"""Unit tests for AI appointment mutation policy helpers."""
import pytest

from app.core.ai_mutation_policy import (
    AI_MUTATIONS_OFF,
    AI_MUTATIONS_PROPOSE,
    normalize_ai_mutations_policy,
)
from app.modules.ai_mutations.service import parse_opt_in, parse_yes_no


def test_normalize_ai_mutations_policy_defaults():
    assert normalize_ai_mutations_policy(None) == AI_MUTATIONS_OFF
    assert normalize_ai_mutations_policy("") == AI_MUTATIONS_OFF
    assert normalize_ai_mutations_policy("invalid") == AI_MUTATIONS_OFF


def test_normalize_ai_mutations_policy_valid():
    assert normalize_ai_mutations_policy("off") == AI_MUTATIONS_OFF
    assert normalize_ai_mutations_policy("PROPOSE_AND_CONFIRM") == AI_MUTATIONS_PROPOSE
    assert normalize_ai_mutations_policy("session_trusted") == "session_trusted"


def test_parse_opt_in():
    assert parse_opt_in("/allow_edit") is True
    assert parse_opt_in("разрешаю редактировать запись") is True
    assert parse_opt_in("хочу записаться") is False


def test_parse_yes_no():
    assert parse_yes_no("да") is True
    assert parse_yes_no("нет") is False
    assert parse_yes_no("может быть") is None


@pytest.mark.asyncio
async def test_integration_settings_tuple_imports():
    from app.modules.integration import service as integration_service

    mode, mem, confirm, mut = integration_service.telegram_ai_settings_from_config(
        {"ai_appointments_mutations": "propose_and_confirm"}
    )
    assert mut == AI_MUTATIONS_PROPOSE
    assert mode == "agent_booking"
    assert isinstance(mem, int)
