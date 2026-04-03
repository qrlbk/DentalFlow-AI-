from fastapi import APIRouter

from .auth import router as auth_router
from .tenant import router as tenant_router
from .client import router as client_router
from .conversation import router as conversation_router
from .scheduling import router as scheduling_router
from .notification import router as notification_router
from .automation import router as automation_router
from .ai import router as ai_router
from .knowledge_base import router as knowledge_base_router
from .analytics import router as analytics_router
from .integration import router as integration_router
from .users import router as users_router
from .admin import router as admin_router
from .widget import router as widget_router
from .ws import router as ws_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(tenant_router, tags=["tenants", "clinics", "branches", "doctors", "services"])
api_router.include_router(client_router, prefix="/clients", tags=["clients"])
api_router.include_router(conversation_router, prefix="/conversations", tags=["conversations"])
api_router.include_router(scheduling_router, prefix="/appointments", tags=["appointments"])
api_router.include_router(notification_router, prefix="/notifications", tags=["notifications"])
api_router.include_router(automation_router, prefix="/automations", tags=["automations"])
api_router.include_router(ai_router, prefix="/ai", tags=["ai"])
api_router.include_router(knowledge_base_router, prefix="/knowledge-base", tags=["knowledge-base"])
api_router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
api_router.include_router(integration_router, prefix="/integrations", tags=["integrations"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(widget_router, prefix="/widget", tags=["widget"])
api_router.include_router(ws_router, prefix="/ws", tags=["websocket"])
