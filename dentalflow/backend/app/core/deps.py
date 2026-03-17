from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .database import get_db
from .exceptions import ForbiddenError, TenantIsolationError, UnauthorizedError
from .security import decode_token

# Optional Redis cache for tenant active check (key: tenant_active:{id}, ttl 60s)
_TENANT_ACTIVE_CACHE_TTL = 60

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
http_bearer = HTTPBearer(auto_error=False)


async def get_raw_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(http_bearer)
    ] = None,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> str | None:
    """Token from Authorization header or from httpOnly cookie."""
    raw = (credentials and credentials.credentials) or token
    if not raw:
        raw = request.cookies.get(settings.auth_cookie_access_name)
    return raw


async def get_current_user_id(
    raw: Annotated[str | None, Depends(get_raw_token)] = None,
) -> str:
    if not raw:
        raise UnauthorizedError("Not authenticated")
    payload = decode_token(raw)
    if not payload or payload.get("type") != "access":
        raise UnauthorizedError("Invalid or expired token")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token payload")
    return user_id


async def get_current_tenant_id(
    raw: Annotated[str | None, Depends(get_raw_token)] = None,
) -> str | None:
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload or payload.get("type") != "access":
        return None
    return payload.get("tenant_id")


async def get_current_user_role(
    raw: Annotated[str | None, Depends(get_raw_token)] = None,
) -> str | None:
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload or payload.get("type") != "access":
        return None
    return payload.get("role")


async def get_current_user_branch_id(
    raw: Annotated[str | None, Depends(get_raw_token)] = None,
) -> str | None:
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload or payload.get("type") != "access":
        return None
    return payload.get("branch_id")


def require_role(*allowed_roles: str):
    async def _require_role(
        user_id: Annotated[str, Depends(get_current_user_id)],
        role: Annotated[str | None, Depends(get_current_user_role)],
    ) -> str:
        if not role:
            raise UnauthorizedError("Role not found in token")
        if role not in allowed_roles:
            raise ForbiddenError(f"Required role: one of {allowed_roles}")
        return user_id

    return _require_role


def require_superadmin(
    user_id: Annotated[str, Depends(get_current_user_id)],
    role: Annotated[str | None, Depends(get_current_user_role)],
) -> str:
    if role != "superadmin":
        raise ForbiddenError("Superadmin access required")
    return user_id


async def require_tenant_access(
    request: Request,
    user_id: Annotated[str, Depends(get_current_user_id)],
    tenant_id: Annotated[str | None, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> tuple[str, str]:
    if not tenant_id:
        raise UnauthorizedError("Tenant context required")
    from app.models.tenant import Tenant
    try:
        tenant_uuid = UUID(tenant_id)
    except ValueError:
        raise UnauthorizedError("Invalid tenant")
    cache_key = f"tenant_active:{tenant_id}"
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        try:
            cached = await redis.get(cache_key)
            if cached == "1":
                return user_id, tenant_id
            if cached == "0":
                raise ForbiddenError("Tenant is inactive or not found")
        except Exception:
            pass
    r = await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    tenant = r.scalar_one_or_none()
    if not tenant or not tenant.is_active:
        if redis is not None:
            try:
                await redis.setex(cache_key, _TENANT_ACTIVE_CACHE_TTL, "0")
            except Exception:
                pass
        raise ForbiddenError("Tenant is inactive or not found")
    if redis is not None:
        try:
            await redis.setex(cache_key, _TENANT_ACTIVE_CACHE_TTL, "1")
        except Exception:
            pass
    return user_id, tenant_id


def check_tenant_id(resource_tenant_id: str | UUID | None, current_tenant_id: str) -> None:
    if resource_tenant_id is None:
        raise TenantIsolationError("Resource has no tenant")
    if str(resource_tenant_id) != str(current_tenant_id):
        raise TenantIsolationError()
