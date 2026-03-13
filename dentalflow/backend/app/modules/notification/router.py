from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.schemas.notification import ReminderCreate, ReminderResponse
from app.modules.notification.service import create_reminder

router = APIRouter()


@router.post("/reminders", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_reminder_route(
    data: ReminderCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    reminder = await create_reminder(db, UUID(tenant_id), data)
    return ReminderResponse.model_validate(reminder)
