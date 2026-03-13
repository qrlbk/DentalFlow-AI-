from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.schemas.automation import AutomationCreate, AutomationResponse
from app.modules.automation.service import create_automation, list_automations

router = APIRouter()


@router.get("", response_model=list[AutomationResponse])
async def list_automations_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_automations(db, UUID(tenant_id))
    return [AutomationResponse.model_validate(a) for a in items]


@router.post("", response_model=AutomationResponse, status_code=status.HTTP_201_CREATED)
async def create_automation_route(
    data: AutomationCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    automation = await create_automation(db, UUID(tenant_id), data)
    return AutomationResponse.model_validate(automation)


@router.post("/follow-up/run")
async def run_followup_route(
    automation_id: UUID,
    conversation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    from app.modules.automation.service import run_followup_for_conversation
    _user_id, tenant_id = user_id_and_tenant
    run = await run_followup_for_conversation(db, UUID(tenant_id), automation_id, conversation_id)
    return {"run_id": str(run.id), "status": run.status}
