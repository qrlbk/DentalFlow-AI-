from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_tenant_access
from app.core.permissions import require_permission
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.client import ClientCreate, ClientMergeRequest, ClientUpdate, ClientResponse, TagCreate, TagResponse
from app.schemas.common import Paginated
from app.modules.client.service import (
    create_client,
    get_client,
    list_clients,
    update_client,
    soft_delete_client,
    find_duplicate_candidates,
    merge_clients,
    create_tag,
    assign_tag,
)
from app.core.exceptions import NotFoundError, AppException

router = APIRouter()


@router.get("", response_model=Paginated[ClientResponse])
async def list_clients_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
):
    _user_id, tenant_id = user_id_and_tenant
    items, total = await list_clients(db, UUID(tenant_id), search=search, page=page, size=size)
    pages = (total + size - 1) // size if total else 0
    return Paginated(
        items=[ClientResponse.model_validate(c) for c in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
async def create_client_route(
    data: ClientCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    user_id, tenant_id = user_id_and_tenant
    client = await create_client(db, UUID(tenant_id), data)
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="client.create",
        entity_type="client",
        entity_id=client.id,
        new_value=ClientResponse.model_validate(client).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return ClientResponse.model_validate(client)


@router.get("/duplicates")
async def get_duplicate_candidates(
    phone: str | None = None,
    email: str | None = None,
    full_name: str | None = None,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    candidates = await find_duplicate_candidates(db, UUID(tenant_id), phone, email, full_name)
    return [
        {"client": ClientResponse.model_validate(c), "confidence": conf}
        for c, conf in candidates
    ]


@router.get("/{client_id}", response_model=ClientResponse)
async def get_client_route(
    client_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    client = await get_client(db, client_id, tenant_id)
    if not client:
        raise NotFoundError("Client not found")
    return ClientResponse.model_validate(client)


@router.get("/{client_id}/export", response_model=ClientResponse)
async def export_client_route(
    client_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    """Export client data (GDPR / data portability)."""
    _user_id, tenant_id = user_id_and_tenant
    client = await get_client(db, client_id, tenant_id)
    if not client:
        raise NotFoundError("Client not found")
    return ClientResponse.model_validate(client)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client_route(
    client_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clients")),
):
    """Soft delete client (right to be forgotten); recorded in audit."""
    user_id, tenant_id = user_id_and_tenant
    client = await soft_delete_client(db, client_id, UUID(tenant_id))
    if not client:
        raise NotFoundError("Client not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="client.delete",
        entity_type="client",
        entity_id=client.id,
        old_value=ClientResponse.model_validate(client).model_dump(mode="json"),
        new_value=None,
        ip_address=get_client_ip(request),
    )


@router.patch("/{client_id}", response_model=ClientResponse)
async def update_client_route(
    client_id: UUID,
    data: ClientUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    user_id, tenant_id = user_id_and_tenant
    existing = await get_client(db, client_id, tenant_id)
    client = await update_client(db, client_id, tenant_id, data)
    if not client:
        raise NotFoundError("Client not found")
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="client.update",
        entity_type="client",
        entity_id=client.id,
        old_value=ClientResponse.model_validate(existing).model_dump(mode="json") if existing else None,
        new_value=ClientResponse.model_validate(client).model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    return ClientResponse.model_validate(client)


@router.post("/{client_id}/merge", response_model=ClientResponse)
async def merge_clients_route(
    client_id: UUID,
    data: ClientMergeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
    _role: str = Depends(require_permission("write:clients")),
):
    if not data.confirmed:
        raise AppException(
            "Merge requires explicit confirmation. Set confirmed=true to merge.",
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error_code": "merge_confirmation_required"},
        )
    user_id, tenant_id = user_id_and_tenant
    client = await merge_clients(
        db, UUID(tenant_id), client_id, data.duplicate_client_id
    )
    await audit_log(
        db,
        tenant_id=UUID(tenant_id),
        user_id=UUID(user_id),
        action="client.merge",
        entity_type="client",
        entity_id=client.id,
        new_value={
            "merged_client_id": str(data.duplicate_client_id),
            "primary_client_id": str(client_id),
        },
        ip_address=get_client_ip(request),
    )
    return ClientResponse.model_validate(client)


@router.post("/{client_id}/tags/{tag_id}")
async def assign_tag_route(
    client_id: UUID,
    tag_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    await assign_tag(db, client_id, tag_id, UUID(user_id_and_tenant[1]))
    return {"ok": True}


# Tags (define before /{client_id} to avoid path conflict)
@router.get("/tags", response_model=list[TagResponse])
async def list_tags_route(
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    from sqlalchemy import select
    from app.models.client import Tag
    _user_id, tenant_id = user_id_and_tenant
    r = await db.execute(select(Tag).where(Tag.tenant_id == UUID(tenant_id)))
    tags = list(r.scalars().all())
    return [TagResponse.model_validate(t) for t in tags]


@router.post("/tags", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
async def create_tag_route(
    data: TagCreate,
    db: AsyncSession = Depends(get_db),
    user_id_and_tenant: tuple[str, str] = Depends(require_tenant_access),
):
    _user_id, tenant_id = user_id_and_tenant
    tag = await create_tag(db, UUID(tenant_id), data)
    return TagResponse.model_validate(tag)
