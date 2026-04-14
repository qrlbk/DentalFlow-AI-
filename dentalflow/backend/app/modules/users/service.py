import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.models.user import User
from app.models.enums import UserRole
from app.schemas.user import UserCreate, UserUpdate
from app.core.exceptions import ConflictError, NotFoundError, ForbiddenError


async def list_users(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    page: int = 1,
    size: int = 20,
) -> tuple[list[User], int]:
    base = select(User).where(User.tenant_id == tenant_id)
    count_r = await db.execute(select(func.count()).select_from(User).where(User.tenant_id == tenant_id))
    total = count_r.scalar() or 0
    q = base.order_by(User.email).offset((page - 1) * size).limit(size)
    r = await db.execute(q)
    return list(r.scalars().all()), total


async def create_user(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    data: UserCreate,
) -> User:
    existing = await db.execute(select(User).where(User.email == data.email.lower()))
    if existing.scalar_one_or_none():
        raise ConflictError("User with this email already exists")
    try:
        role = UserRole(data.role)
    except ValueError:
        raise ForbiddenError(f"Invalid role: {data.role}")
    if role == UserRole.SUPERADMIN:
        raise ForbiddenError("Cannot create superadmin via tenant API")
    user = User(
        tenant_id=tenant_id,
        email=data.email.lower().strip(),
        password_hash=get_password_hash(data.password),
        role=role,
        branch_id=data.branch_id,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


async def update_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    data: UserUpdate,
) -> User:
    r = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == tenant_id)
    )
    user = r.scalar_one_or_none()
    if not user:
        raise NotFoundError("User not found")
    if data.role is not None:
        try:
            new_role = UserRole(data.role)
        except ValueError:
            raise ForbiddenError(f"Invalid role: {data.role}")
        if new_role == UserRole.SUPERADMIN:
            raise ForbiddenError("Cannot assign superadmin role")
        if user.role == UserRole.OWNER and new_role != UserRole.OWNER:
            raise ForbiddenError("Cannot change clinic owner role")
        user.role = new_role
    if data.branch_id is not None:
        user.branch_id = data.branch_id
    if data.is_active is not None:
        if user.role == UserRole.OWNER and data.is_active is False:
            raise ForbiddenError("Cannot deactivate clinic owner")
        user.is_active = data.is_active
    await db.flush()
    return user


async def deactivate_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> User:
    r = await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == tenant_id)
    )
    user = r.scalar_one_or_none()
    if not user:
        raise NotFoundError("User not found")
    if user.role == UserRole.OWNER:
        raise ForbiddenError("Cannot deactivate clinic owner")
    user.is_active = False
    await db.flush()
    return user
