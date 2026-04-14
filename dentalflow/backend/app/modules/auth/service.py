import uuid
from typing import Optional
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User
from app.models.tenant import Tenant, Clinic
from app.models.enums import UserRole, TenantPlan
from app.schemas.auth import RegisterClinicRequest, UserResponse
from app.core.exceptions import UnauthorizedError, NotFoundError


def _slugify(name: str) -> str:
    import re
    import unicodedata

    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[-\s]+", "-", s)
    s = (s[:100] or "clinic").strip()
    return unicodedata.normalize("NFC", s)


async def register_clinic(db: AsyncSession, data: RegisterClinicRequest) -> tuple[User, Tenant]:
    existing = await db.execute(select(User).where(User.email == data.admin_email))
    if existing.scalar_one_or_none():
        raise UnauthorizedError("Email already registered")
    slug = _slugify(data.clinic_name)
    slug_base = slug
    n = 0
    while True:
        r = await db.execute(select(Tenant).where(Tenant.slug == slug))
        if r.scalar_one_or_none() is None:
            break
        n += 1
        slug = f"{slug_base}-{n}"
    tenant = Tenant(
        name=data.clinic_name,
        slug=slug,
        plan=TenantPlan.BASIC,
        is_active=True,
    )
    db.add(tenant)
    await db.flush()
    clinic = Clinic(tenant_id=tenant.id, name=data.clinic_name)
    db.add(clinic)
    await db.flush()
    user = User(
        tenant_id=tenant.id,
        email=data.admin_email,
        password_hash=get_password_hash(data.admin_password),
        role=UserRole.OWNER,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user, tenant


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        return None
    if not user.is_active:
        return None
    now = datetime.utcnow()
    # Ban semantics:
    # - ban_until is null + ban_reason is set => banned forever
    # - ban_until is set and is in the future => banned until that time
    if user.ban_reason and (user.ban_until is None or user.ban_until > now):
        return None
    return user


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def update_user_password(db: AsyncSession, user_id: uuid.UUID, new_password: str) -> Optional[User]:
    from app.core.security import get_password_hash
    user = await get_user_by_id(db, user_id)
    if not user:
        return None
    user.password_hash = get_password_hash(new_password)
    await db.flush()
    return user
