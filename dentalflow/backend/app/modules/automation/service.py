import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.automation import Automation, AutomationRun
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
