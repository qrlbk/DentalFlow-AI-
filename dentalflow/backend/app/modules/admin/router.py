import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_superadmin, require_tenant_access
from app.core.permissions import require_permission
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.tenant import TenantResponse
from app.schemas.audit import AuditLogResponse
from app.schemas.user import UserBanRequest, UserResponse
from app.schemas.analytics import DashboardResponse
from app.modules.admin.service import (
    ban_user_global,
    deactivate_user_global,
    get_global_analytics_dashboard,
    list_audit_logs,
    list_tenants,
    list_users_superadmin,
    unban_user_global,
)
from app.modules.analytics.service import get_dashboard

logger = logging.getLogger(__name__)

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


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs_route(
    entity_type: str | None = Query(None),
    action: str | None = Query(None),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("read:*")),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_audit_logs(
        db, UUID(tenant_id),
        entity_type=entity_type, action=action,
        from_date=from_date, to_date=to_date,
        page=page, size=size,
    )
    return [AuditLogResponse.model_validate(a) for a in items]


@router.get("/users", response_model=list[UserResponse])
async def list_users_route(
    db: AsyncSession = Depends(get_db),
    _admin_id: str = Depends(require_superadmin),
    tenant_id: UUID | None = Query(None),
    email: str | None = Query(None),
    role: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    items = await list_users_superadmin(
        db,
        page=page,
        size=size,
        tenant_id=tenant_id,
        email=email,
        role=role,
    )
    return [UserResponse.model_validate(u) for u in items]


@router.patch("/users/{target_user_id}/ban", response_model=UserResponse)
async def ban_user_route(
    target_user_id: UUID,
    request: Request,
    data: UserBanRequest,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(require_superadmin),
):
    admin_uuid = UUID(admin_id)
    user, old, new = await ban_user_global(
        db,
        target_user_id,
        ban_until=data.ban_until,
        ban_reason=data.ban_reason,
    )

    await audit_log(
        db,
        tenant_id=user.tenant_id,
        user_id=admin_uuid,
        action="user.ban",
        entity_type="user",
        entity_id=user.id,
        old_value=old,
        new_value=new,
        ip_address=get_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.patch("/users/{target_user_id}/unban", response_model=UserResponse)
async def unban_user_route(
    target_user_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(require_superadmin),
):
    admin_uuid = UUID(admin_id)
    user, old, new = await unban_user_global(db, target_user_id)
    await audit_log(
        db,
        tenant_id=user.tenant_id,
        user_id=admin_uuid,
        action="user.unban",
        entity_type="user",
        entity_id=user.id,
        old_value=old,
        new_value=new,
        ip_address=get_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.delete("/users/{target_user_id}", response_class=Response, status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_user_route(
    target_user_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin_id: str = Depends(require_superadmin),
):
    admin_uuid = UUID(admin_id)
    user, old, new = await deactivate_user_global(db, target_user_id)
    await audit_log(
        db,
        tenant_id=user.tenant_id,
        user_id=admin_uuid,
        action="user.deactivate",
        entity_type="user",
        entity_id=user.id,
        old_value=old,
        new_value=new,
        ip_address=get_client_ip(request),
    )
    # Commit is handled by get_db's yield/commit.
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/analytics/dashboard", response_model=DashboardResponse)
async def admin_analytics_dashboard_route(
    db: AsyncSession = Depends(get_db),
    _admin_id: str = Depends(require_superadmin),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    tenant_id: UUID | None = Query(None),
):
    if tenant_id:
        return await get_dashboard(db, tenant_id, from_date=from_date, to_date=to_date, branch_id=None)
    return await get_global_analytics_dashboard(db, from_date=from_date, to_date=to_date)


@router.get("/health")
async def health_route(
    db: AsyncSession = Depends(get_db),
    _admin_id: str = Depends(require_superadmin),
):
    """Deep health check: DB, Redis, integrations config (superadmin only)."""
    checks: dict = {"timestamp": datetime.utcnow().isoformat()}

    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
        logger.exception("admin health: database check failed")

    try:
        import redis
        r = redis.from_url(settings.redis_url, socket_connect_timeout=2)
        r.ping()
        r.close()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"
        logger.exception("admin health: redis check failed")

    checks["openai_configured"] = bool(settings.openai_api_key)
    checks["whatsapp_configured"] = bool(settings.whatsapp_phone_number_id and settings.whatsapp_api_token)
    checks["smtp_configured"] = bool(settings.smtp_host)

    all_ok = checks.get("database") == "ok" and checks.get("redis") == "ok"
    checks["status"] = "ok" if all_ok else "degraded"
    return checks
