import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.automation import Automation, AutomationRun
from app.models.conversation import Conversation
from app.models.enums import AutomationScenarioType
from app.schemas.automation import AutomationCreate


async def create_automation(
    db: AsyncSession, tenant_id: uuid.UUID, data: AutomationCreate
) -> Automation:
    automation = Automation(
        tenant_id=tenant_id,
        scenario_type=AutomationScenarioType(data.scenario_type),
        config=data.config,
        is_active=data.is_active,
    )
    db.add(automation)
    await db.flush()
    return automation


async def list_automations(db: AsyncSession, tenant_id: uuid.UUID):
    r = await db.execute(select(Automation).where(Automation.tenant_id == tenant_id))
    return list(r.scalars().all())


async def run_followup_for_conversation(
    db: AsyncSession, tenant_id: uuid.UUID, automation_id: uuid.UUID, conversation_id: uuid.UUID
) -> AutomationRun:
    run = AutomationRun(
        tenant_id=tenant_id,
        automation_id=automation_id,
        conversation_id=conversation_id,
        status="started",
        started_at=datetime.utcnow(),
    )
    db.add(run)
    await db.flush()
    return run


async def create_runs_for_cancelled_appointment(
    db: AsyncSession, tenant_id: uuid.UUID, client_id: uuid.UUID
) -> list[AutomationRun]:
    """Find latest conversation for client and create AutomationRuns for each active APPOINTMENT_CANCELLED automation."""
    r = await db.execute(
        select(Conversation)
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.client_id == client_id,
        )
        .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
        .limit(1)
    )
    conv = r.scalar_one_or_none()
    if not conv:
        return []
    r = await db.execute(
        select(Automation).where(
            Automation.tenant_id == tenant_id,
            Automation.scenario_type == AutomationScenarioType.APPOINTMENT_CANCELLED,
            Automation.is_active == True,
        )
    )
    automations = list(r.scalars().all())
    runs = []
    for automation in automations:
        run = AutomationRun(
            tenant_id=tenant_id,
            automation_id=automation.id,
            conversation_id=conv.id,
            status="started",
            started_at=datetime.utcnow(),
        )
        db.add(run)
        await db.flush()
        runs.append(run)
    return runs
