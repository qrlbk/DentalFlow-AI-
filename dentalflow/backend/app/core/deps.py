from typing import Annotated
from uuid import UUID

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_db
from .exceptions import ForbiddenError, TenantIsolationError, UnauthorizedError
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
http_bearer = HTTPBearer(auto_error=False)


async def get_current_user_id(
    credentials: Annotated[
    HTTPAuthorizationCredentials | None, Depends(http_bearer)
    ] = None,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> str:
    raw = (credentials and credentials.credentials) or token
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
    credentials: Annotated[
    HTTPAuthorizationCredentials | None, Depends(http_bearer)
    ] = None,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> str | None:
    raw = (credentials and credentials.credentials) or token
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload:
        return None
    return payload.get("tenant_id")


async def get_current_user_role(
    credentials: Annotated[
    HTTPAuthorizationCredentials | None, Depends(http_bearer)
    ] = None,
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
) -> str | None:
    raw = (credentials and credentials.credentials) or token
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload:
        return None
    return payload.get("role")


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


def require_tenant_access(
    user_id: Annotated[str, Depends(get_current_user_id)],
    tenant_id: Annotated[str | None, Depends(get_current_tenant_id)],
) -> tuple[str, str]:
    if not tenant_id:
        raise UnauthorizedError("Tenant context required")
    return user_id, tenant_id


def check_tenant_id(resource_tenant_id: str | UUID | None, current_tenant_id: str) -> None:
    if resource_tenant_id is None:
        return
    if str(resource_tenant_id) != str(current_tenant_id):
        raise TenantIsolationError()
