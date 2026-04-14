import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.core.config import settings
from app.core.security import decode_token, decode_widget_session_token
from app.core.pubsub import (
    inbox_channel,
    widget_client_channel,
    start_subscriber_thread,
)

router = APIRouter()
_logger = logging.getLogger(__name__)


@router.websocket("/inbox")
async def ws_inbox(
    websocket: WebSocket,
    token: str | None = Query(None, alias="token"),
):
    """WebSocket for operators: JWT from query (legacy) or from cookie."""
    await websocket.accept()
    if not token:
        token = websocket.cookies.get(settings.auth_cookie_access_name)
    payload = decode_token(token) if token else None
    if not payload or payload.get("type") != "access":
        await websocket.close(code=4001, reason="Invalid or expired token")
        return
    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        await websocket.close(code=4002, reason="Tenant required")
        return
    channel = inbox_channel(str(tenant_id))
    queue: asyncio.Queue = asyncio.Queue()
    start_subscriber_thread(channel, queue, asyncio.get_event_loop())
    try:
        while True:
            try:
                msg = await asyncio.wait_for(queue.get(), timeout=30.0)
                await websocket.send_json(msg)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
            except WebSocketDisconnect:
                break
    except Exception:
        _logger.exception("ws_inbox loop error")
    finally:
        try:
            await websocket.close()
        except Exception:
            _logger.debug("ws_inbox close failed", exc_info=True)


@router.websocket("/widget/{session_token:path}")
async def ws_widget(websocket: WebSocket, session_token: str):
    """WebSocket for widget: connect with session_token to receive operator replies."""
    await websocket.accept()
    payload = decode_widget_session_token(session_token)
    if not payload:
        await websocket.close(code=4001, reason="Invalid or expired session")
        return
    client_id = payload.get("client_id")
    if not client_id:
        await websocket.close(code=4002, reason="Invalid session")
        return
    channel = widget_client_channel(client_id)
    queue: asyncio.Queue = asyncio.Queue()
    start_subscriber_thread(channel, queue, asyncio.get_event_loop())
    try:
        while True:
            try:
                msg = await asyncio.wait_for(queue.get(), timeout=30.0)
                await websocket.send_json(msg)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
            except WebSocketDisconnect:
                break
    except Exception:
        _logger.exception("ws_widget loop error")
    finally:
        try:
            await websocket.close()
        except Exception:
            _logger.debug("ws_widget close failed", exc_info=True)
