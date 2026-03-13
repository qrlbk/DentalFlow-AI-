from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant


async def list_tenants(db: AsyncSession, page: int = 1, size: int = 20):
    q = select(Tenant).offset((page - 1) * size).limit(size).order_by(Tenant.id)
    r = await db.execute(q)
    return list(r.scalars().all())
