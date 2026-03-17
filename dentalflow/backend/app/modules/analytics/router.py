from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.schemas.analytics import DashboardResponse
from app.modules.analytics.service import get_dashboard

router = APIRouter()


@router.get("/dashboard", response_model=DashboardResponse)
async def dashboard_route(
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    branch_id: UUID | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    return await get_dashboard(db, UUID(tenant_id), from_date=from_date, to_date=to_date, branch_id=branch_id)
