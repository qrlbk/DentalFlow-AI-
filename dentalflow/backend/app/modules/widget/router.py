from fastapi import APIRouter, Depends, HTTPException, Query

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.widget import service as widget_service
from app.modules.widget.schemas import (
    WidgetInitRequest,
    WidgetInitResponse,
    WidgetSendMessageRequest,
    WidgetSendMessageResponse,
    WidgetStatusResponse,
)

router = APIRouter()


@router.post("/init", response_model=WidgetInitResponse)
async def widget_init(
    body: WidgetInitRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await widget_service.widget_init(db, body.tenant_slug, body.session_token)
    if not result:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return WidgetInitResponse(**result)


@router.get("/init", response_model=WidgetInitResponse)
async def widget_init_get(
    tenant_slug: str = Query(...),
    session_token: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # Support GET to avoid 405 when clients/prefetchers hit this endpoint directly.
    result = await widget_service.widget_init(db, tenant_slug, session_token)
    if not result:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return WidgetInitResponse(**result)


@router.post("/messages", response_model=WidgetSendMessageResponse)
async def widget_send_message(
    body: WidgetSendMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await widget_service.widget_send_message(
        db, body.session_token, body.text
    )
    if not result:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return WidgetSendMessageResponse(**result)


@router.get("/messages")
async def widget_get_messages(
    session_token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await widget_service.widget_get_messages(db, session_token)
    if result is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return {"messages": result}


@router.get("/status", response_model=WidgetStatusResponse)
async def widget_status(
    session_token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await widget_service.widget_get_status(db, session_token)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return WidgetStatusResponse(**result)
