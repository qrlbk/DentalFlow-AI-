"""
Redis pub/sub wrapper for broadcasting between app instances.
Use for WebSocket: publish events so all connected clients (inbox or widget) receive updates.
"""
import asyncio
import json
from typing import Any

from app.core.config import settings

_redis_pub = None


def _get_redis():
    global _redis_pub
    if _redis_pub is None:
        import redis
        _redis_pub = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_pub


def publish(channel: str, message: dict[str, Any]) -> None:
    """Publish a JSON message to a channel (sync, for use from request handlers)."""
    r = _get_redis()
    r.publish(channel, json.dumps(message))


def inbox_channel(tenant_id: str) -> str:
    return f"inbox:tenant:{tenant_id}"


def widget_channel(session_token: str) -> str:
    """Session token may contain dots (JWT); use for backward compatibility."""
    return f"widget:session:{session_token}"


def widget_client_channel(client_id: str) -> str:
    """Channel for pushing operator replies to widget (by client_id so reply reaches the right visitor)."""
    return f"widget:client:{client_id}"


import threading
from typing import Optional

_loop: Optional[asyncio.AbstractEventLoop] = None


def set_event_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def start_subscriber_thread(channel: str, queue: asyncio.Queue, loop: Optional[asyncio.AbstractEventLoop] = None) -> threading.Thread:
    """Start a daemon thread that subscribes to Redis and puts messages into queue via loop. Returns the thread."""
    el = loop or _loop or asyncio.get_event_loop()

    def run():
        import redis
        r = redis.from_url(settings.redis_url, decode_responses=True)
        pubsub = r.pubsub()
        pubsub.subscribe(channel)
        try:
            for msg in pubsub.listen():
                if msg.get("type") == "message" and msg.get("data"):
                    try:
                        data = json.loads(msg["data"]) if isinstance(msg["data"], str) else msg["data"]
                        el.call_soon_threadsafe(queue.put_nowait, data)
                    except (json.JSONDecodeError, TypeError):
                        pass
        finally:
            try:
                pubsub.unsubscribe(channel)
                pubsub.close()
            except Exception:
                pass
            r.close()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t
