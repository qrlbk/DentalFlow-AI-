from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.schemas.knowledge_base import (
    KnowledgeBaseItemCreate,
    KnowledgeBaseItemUpdate,
    KnowledgeBaseItemResponse,
)
from app.modules.knowledge_base.service import (
    list_knowledge_items,
    get_knowledge_item,
    create_knowledge_item,
    update_knowledge_item,
    delete_knowledge_item,
)
from app.core.exceptions import NotFoundError

router = APIRouter()


@router.get("", response_model=list[KnowledgeBaseItemResponse])
async def list_route(
    language: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    items = await list_knowledge_items(db, UUID(tenant_id), language=language, limit=limit)
    return [KnowledgeBaseItemResponse.model_validate(i) for i in items]


@router.post("", response_model=KnowledgeBaseItemResponse, status_code=status.HTTP_201_CREATED)
async def create_route(
    data: KnowledgeBaseItemCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    item = await create_knowledge_item(db, UUID(tenant_id), data)
    return KnowledgeBaseItemResponse.model_validate(item)


@router.get("/{item_id}", response_model=KnowledgeBaseItemResponse)
async def get_route(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    item = await get_knowledge_item(db, item_id, UUID(tenant_id))
    if not item:
        raise NotFoundError("Knowledge base item not found")
    return KnowledgeBaseItemResponse.model_validate(item)


@router.patch("/{item_id}", response_model=KnowledgeBaseItemResponse)
async def update_route(
    item_id: UUID,
    data: KnowledgeBaseItemUpdate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    item = await update_knowledge_item(db, item_id, UUID(tenant_id), data)
    if not item:
        raise NotFoundError("Knowledge base item not found")
    return KnowledgeBaseItemResponse.model_validate(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_route(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    ok = await delete_knowledge_item(db, item_id, UUID(tenant_id))
    if not ok:
        raise NotFoundError("Knowledge base item not found")
