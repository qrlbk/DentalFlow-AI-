from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_superadmin
from app.schemas.tenant import TenantResponse
from app.modules.admin.service import list_tenants

router = APIRouter()


@router.get("/tenants", response_model=list[TenantResponse])
async def list_tenants_route(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(require_superadmin),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    items = await list_tenants(db, page=page, size=size)
    return [
        TenantResponse(
            id=t.id,
            name=t.name,
            slug=t.slug,
            plan=t.plan.value,
            is_active=t.is_active,
        )
        for t in items
    ]


@router.get("/health")
async def health_route():
    return {"status": "ok", "service": "admin"}
