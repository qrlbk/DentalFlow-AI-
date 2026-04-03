from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.permissions import require_permission
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.user import UserCreate, UserUpdate, UserResponse
from app.modules.users.service import list_users, create_user, update_user, deactivate_user

router = APIRouter()


@router.get("", response_model=list[UserResponse])
async def list_users_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("read:*")),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    _user_id, tenant_id = user_id_and_tenant
    users, _total = await list_users(db, UUID(tenant_id), page=page, size=size)
    return [UserResponse.model_validate(u) for u in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user_route(
    data: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    user = await create_user(db, UUID(tenant_id), data)
    await audit_log(
        db, tenant_id=UUID(tenant_id), user_id=UUID(user_id),
        action="user.create", entity_type="user", entity_id=user.id,
        ip_address=get_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.patch("/{target_user_id}", response_model=UserResponse)
async def update_user_route(
    target_user_id: UUID,
    data: UserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    user = await update_user(db, target_user_id, UUID(tenant_id), data)
    await audit_log(
        db, tenant_id=UUID(tenant_id), user_id=UUID(user_id),
        action="user.update", entity_type="user", entity_id=target_user_id,
        new_value=data.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    return UserResponse.model_validate(user)


@router.delete("/{target_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_user_route(
    target_user_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clinics")),
):
    user_id, tenant_id = user_id_and_tenant
    await deactivate_user(db, target_user_id, UUID(tenant_id))
    await audit_log(
        db, tenant_id=UUID(tenant_id), user_id=UUID(user_id),
        action="user.deactivate", entity_type="user", entity_id=target_user_id,
        ip_address=get_client_ip(request),
    )
