import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client, Tag, ClientTag
from app.models.enums import ClientStatus
from app.schemas.client import ClientCreate, ClientUpdate, TagCreate
from app.core.exceptions import NotFoundError


async def create_client(db: AsyncSession, tenant_id: uuid.UUID, data: ClientCreate) -> Client:
    now = datetime.utcnow()
    client = Client(
        tenant_id=tenant_id,
        full_name=data.full_name,
        phone=data.phone,
        email=data.email,
        language=data.language,
        source_channel=data.source_channel,
        preferred_branch_id=data.preferred_branch_id,
        first_contact_at=now,
        last_contact_at=now,
        status=ClientStatus.LEAD,
    )
    db.add(client)
    await db.flush()
    return client


async def get_client(
    db: AsyncSession, client_id: uuid.UUID, tenant_id: uuid.UUID
) -> Client | None:
    r = await db.execute(
        select(Client).where(Client.id == client_id, Client.tenant_id == tenant_id)
    )
    return r.scalar_one_or_none()


async def get_client_by_email(
    db: AsyncSession, tenant_id: uuid.UUID, email: str
) -> Client | None:
    if not email or not email.strip():
        return None
    r = await db.execute(
        select(Client).where(
            Client.tenant_id == tenant_id,
            func.lower(Client.email) == email.strip().lower(),
        )
    )
    return r.scalar_one_or_none()


async def list_clients(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    search: str | None = None,
    page: int = 1,
    size: int = 20,
):
    q = select(Client).where(Client.tenant_id == tenant_id)
    if search:
        q = q.where(
            or_(
                Client.full_name.ilike(f"%{search}%"),
                Client.phone.ilike(f"%{search}%"),
                Client.email.ilike(f"%{search}%"),
            )
        )
    count_q = select(func.count()).select_from(Client).where(Client.tenant_id == tenant_id)
    if search:
        count_q = count_q.where(
            or_(
                Client.full_name.ilike(f"%{search}%"),
                Client.phone.ilike(f"%{search}%"),
                Client.email.ilike(f"%{search}%"),
            )
        )
    total_r = await db.execute(count_q)
    total = total_r.scalar() or 0
    q = q.offset((page - 1) * size).limit(size).order_by(Client.last_contact_at.desc().nullslast())
    r = await db.execute(q)
    items = list(r.scalars().all())
    return items, total


async def update_client(
    db: AsyncSession, client_id: uuid.UUID, tenant_id: uuid.UUID, data: ClientUpdate
) -> Client | None:
    client = await get_client(db, client_id, tenant_id)
    if not client:
        return None
    if data.full_name is not None:
        client.full_name = data.full_name
    if data.phone is not None:
        client.phone = data.phone
    if data.email is not None:
        client.email = data.email
    if data.language is not None:
        client.language = data.language
    if data.preferred_branch_id is not None:
        client.preferred_branch_id = data.preferred_branch_id
    if data.status is not None:
        client.status = ClientStatus(data.status)
    if data.notes is not None:
        client.notes = data.notes
    await db.flush()
    return client


def _dedupe_confidence(phone_match: bool, email_match: bool, name_partial: bool) -> float:
    if phone_match and email_match:
        return 1.0
    if phone_match or email_match:
        return 0.9 if name_partial else 0.8
    if name_partial:
        return 0.5
    return 0.0


async def find_duplicate_candidates(
    db: AsyncSession, tenant_id: uuid.UUID, phone: str | None, email: str | None, full_name: str | None
) -> list[tuple[Client, float]]:
    q = select(Client).where(Client.tenant_id == tenant_id)
    conditions = []
    if phone:
        conditions.append(Client.phone == phone)
    if email:
        conditions.append(Client.email == email)
    if not conditions:
        return []
    q = q.where(or_(*conditions))
    r = await db.execute(q)
    candidates = list(r.scalars().all())
    result = []
    name_lower = (full_name or "").lower().split()
    for c in candidates:
        conf = _dedupe_confidence(
            phone_match=bool(phone and c.phone and c.phone == phone),
            email_match=bool(email and c.email and c.email == email),
            name_partial=bool(
                name_lower and c.full_name
                and any(part in (c.full_name or "").lower() for part in name_lower)
            ),
        )
        result.append((c, conf))
    return sorted(result, key=lambda x: -x[1])


async def create_tag(db: AsyncSession, tenant_id: uuid.UUID, data: TagCreate) -> Tag:
    tag = Tag(tenant_id=tenant_id, name=data.name, color=data.color)
    db.add(tag)
    await db.flush()
    return tag


async def assign_tag(db: AsyncSession, client_id: uuid.UUID, tag_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    client = await get_client(db, client_id, tenant_id)
    if not client:
        raise NotFoundError("Client not found")
    r = await db.execute(
        select(ClientTag).where(ClientTag.client_id == client_id, ClientTag.tag_id == tag_id)
    )
    if r.scalar_one_or_none():
        return
    db.add(ClientTag(client_id=client_id, tag_id=tag_id))
    await db.flush()
