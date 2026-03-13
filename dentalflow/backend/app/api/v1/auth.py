from fastapi import APIRouter

from app.modules.auth.router import router as auth_router

router = auth_router
