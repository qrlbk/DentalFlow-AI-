from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.modules.widget import service as widget_service
from app.modules.widget.schemas import (
    WidgetInitRequest,
    WidgetInitResponse,
    WidgetSendMessageRequest,
    WidgetSendMessageResponse,
    WidgetStatusResponse,
    WidgetTranscribeResponse,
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


@router.post("/transcribe", response_model=WidgetTranscribeResponse)
async def widget_transcribe(
    db: AsyncSession = Depends(get_db),
    session_token: str = Form(...),
    language: str | None = Form(None),
    audio: UploadFile = File(...),
):
    raw = await audio.read()
    max_bytes = int(settings.transcription_max_bytes)
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail="Audio file too large")
    filename = (audio.filename or "recording.webm").strip() or "recording.webm"
    try:
        text = await widget_service.widget_transcribe_audio(
            db, session_token, raw, filename, audio.content_type, language
        )
    except ValueError as e:
        msg = str(e)
        if "openai_api_key" in msg:
            raise HTTPException(status_code=503, detail="Transcription is not configured") from e
        if "unsupported_audio_mime" in msg or "audio_too_large" in msg:
            raise HTTPException(status_code=400, detail=msg) from e
        raise HTTPException(status_code=502, detail=msg) from e
    if text is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return WidgetTranscribeResponse(text=text or "")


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
