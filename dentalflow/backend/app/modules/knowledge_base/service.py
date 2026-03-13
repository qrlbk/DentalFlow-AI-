import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_base import KnowledgeBaseItem
from app.schemas.knowledge_base import KnowledgeBaseItemCreate, KnowledgeBaseItemUpdate
from app.core.exceptions import NotFoundError


async def get_tenant_knowledge_context(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    limit: int = 10,
    language: str | None = None,
) -> str:
    """Return a string block of Q/A pairs for use in AI system prompt."""
    items = await list_knowledge_items(db, tenant_id, language=language, limit=limit)
    if not items:
        return ""
    lines = ["База знаний клиники:"]
    for i in items:
        lines.append(f"В: {i.question}")
        lines.append(f"О: {i.answer}")
    return "\n".join(lines)


async def list_knowledge_items(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    language: str | None = None,
    limit: int = 50,
) -> list[KnowledgeBaseItem]:
    q = select(KnowledgeBaseItem).where(KnowledgeBaseItem.tenant_id == tenant_id)
    if language:
        q = q.where(
            (KnowledgeBaseItem.language == language) | (KnowledgeBaseItem.language.is_(None))
        )
    q = q.order_by(KnowledgeBaseItem.id).limit(limit)
    r = await db.execute(q)
    return list(r.scalars().all())


async def get_knowledge_item(
    db: AsyncSession,
    item_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> KnowledgeBaseItem | None:
    r = await db.execute(
        select(KnowledgeBaseItem).where(
            KnowledgeBaseItem.id == item_id,
            KnowledgeBaseItem.tenant_id == tenant_id,
        )
    )
    return r.scalar_one_or_none()


async def create_knowledge_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    data: KnowledgeBaseItemCreate,
) -> KnowledgeBaseItem:
    item = KnowledgeBaseItem(
        tenant_id=tenant_id,
        category=data.category,
        question=data.question,
        answer=data.answer,
        language=data.language,
    )
    db.add(item)
    await db.flush()
    return item


async def update_knowledge_item(
    db: AsyncSession,
    item_id: uuid.UUID,
    tenant_id: uuid.UUID,
    data: KnowledgeBaseItemUpdate,
) -> KnowledgeBaseItem | None:
    item = await get_knowledge_item(db, item_id, tenant_id)
    if not item:
        return None
    if data.category is not None:
        item.category = data.category
    if data.question is not None:
        item.question = data.question
    if data.answer is not None:
        item.answer = data.answer
    if data.language is not None:
        item.language = data.language
    await db.flush()
    return item


async def delete_knowledge_item(
    db: AsyncSession,
    item_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> bool:
    item = await get_knowledge_item(db, item_id, tenant_id)
    if not item:
        return False
    await db.delete(item)
    await db.flush()
    return True
