import asyncio
import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.email import send_email_sync
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    create_password_reset_token,
    decode_password_reset_token,
    revoke_access_token_jti_from_raw,
)
from app.core.deps import get_current_user_id, get_current_user_role
from app.core.exceptions import UnauthorizedError
from app.core.audit import log as audit_log, get_client_ip
from app.schemas.auth import (
    LoginRequest,
    RegisterClinicRequest,
    ForgotPasswordRequest,
    RefreshRequest,
    ResetPasswordRequest,
    UserResponse,
)
from app.schemas.common import Token
from app.modules.auth.service import (
    register_clinic,
    authenticate_user,
    get_user_by_id,
    get_user_by_email,
    update_user_password,
)

router = APIRouter()
_logger = logging.getLogger(__name__)

COOKIE_MAX_AGE_ACCESS = 60 * 60  # 1 hour
COOKIE_MAX_AGE_REFRESH = 60 * 60 * 24 * 7  # 7 days
COOKIE_PATH = "/"
COOKIE_SECURE = settings.environment == "production"
COOKIE_SAMESITE = "lax"


def _token_response(access_token: str, refresh_token: str, role: str) -> JSONResponse:
    content = Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=COOKIE_MAX_AGE_ACCESS,
    ).model_dump()
    response = JSONResponse(content=content)
    response.set_cookie(
        key=settings.auth_cookie_access_name,
        value=access_token,
        max_age=COOKIE_MAX_AGE_ACCESS,
        path=COOKIE_PATH,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )
    response.set_cookie(
        key=settings.auth_cookie_refresh_name,
        value=refresh_token,
        max_age=COOKIE_MAX_AGE_REFRESH,
        path=COOKIE_PATH,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )
    response.set_cookie(
        key=settings.auth_cookie_role_name,
        value=role,
        max_age=COOKIE_MAX_AGE_ACCESS,
        path=COOKIE_PATH,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )
    return response


@router.post("/register", response_model=Token)
async def register(
    request: Request,
    data: RegisterClinicRequest,
    db: AsyncSession = Depends(get_db),
):
    user, tenant = await register_clinic(db, data)
    try:
        await audit_log(
            db,
            tenant_id=tenant.id,
            user_id=user.id,
            action="clinic_registered",
            entity_type="tenant",
            entity_id=tenant.id,
            ip_address=get_client_ip(request),
        )
    except Exception:
        _logger.warning("audit_log failed on register", exc_info=True)
    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=tenant.id,
        role=user.role.value,
        branch_id=str(user.branch_id) if user.branch_id else None,
    )
    refresh_token = create_refresh_token(str(user.id))
    return _token_response(access_token, refresh_token, user.role.value)


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    user = await authenticate_user(db, data.email, data.password)
    if not user:
        raise UnauthorizedError("Invalid email or password")
    try:
        await audit_log(
            db,
            tenant_id=user.tenant_id,
            user_id=user.id,
            action="user_logged_in",
            entity_type="user",
            entity_id=user.id,
            ip_address=get_client_ip(request),
        )
    except Exception:
        _logger.warning("audit_log failed on login", exc_info=True)
    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=user.tenant_id,
        role=user.role.value,
        branch_id=str(user.branch_id) if user.branch_id else None,
    )
    refresh_token = create_refresh_token(str(user.id))
    return _token_response(access_token, refresh_token, user.role.value)


@router.post("/refresh", response_model=Token)
async def refresh(
    request: Request,
    body: RefreshRequest | None = Body(None),
    db: AsyncSession = Depends(get_db),
):
    refresh_token = (body.refresh_token if body else None) or request.cookies.get(
        settings.auth_cookie_refresh_name
    )
    if not refresh_token:
        raise UnauthorizedError("Invalid refresh token")
    payload = decode_refresh_token(refresh_token)
    if not payload:
        raise UnauthorizedError("Invalid refresh token")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token")
    user = await get_user_by_id(db, UUID(user_id))
    if not user or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    now = datetime.utcnow()
    if user.ban_reason and (user.ban_until is None or user.ban_until > now):
        raise UnauthorizedError("User is banned")
    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=user.tenant_id,
        role=user.role.value,
        branch_id=str(user.branch_id) if user.branch_id else None,
    )
    new_refresh = create_refresh_token(str(user.id))
    return _token_response(access_token, new_refresh, user.role.value)


@router.post("/logout")
async def logout(request: Request):
    """Clear auth cookies and revoke current access token (jti) when Redis is available."""
    raw = request.cookies.get(settings.auth_cookie_access_name)
    revoke_access_token_jti_from_raw(raw)
    response = JSONResponse(content={"message": "Logged out"})
    for name in (
        settings.auth_cookie_access_name,
        settings.auth_cookie_refresh_name,
        settings.auth_cookie_role_name,
    ):
        response.delete_cookie(key=name, path=COOKIE_PATH)
    return response


@router.post("/forgot-password")
async def forgot_password(
    data: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    user = await get_user_by_email(db, data.email)
    if user and user.is_active:
        token = create_password_reset_token(str(user.id))
        reset_url = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        body = f"Здравствуйте.\n\nДля сброса пароля перейдите по ссылке (действует 1 час):\n{reset_url}\n\nЕсли вы не запрашивали сброс, проигнорируйте это письмо."
        await asyncio.to_thread(send_email_sync, user.email, "Сброс пароля — DentalFlow AI", body)
    return {"message": "If the email exists, a reset link has been sent."}


@router.post("/reset-password")
async def reset_password(
    data: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    payload = decode_password_reset_token(data.token)
    if not payload:
        raise UnauthorizedError("Invalid or expired reset token")
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token")
    user = await update_user_password(db, UUID(user_id), data.new_password)
    if not user:
        raise UnauthorizedError("User not found")
    return {"message": "Password has been reset. You can log in with your new password."}


@router.get("/me", response_model=UserResponse)
async def me(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    user = await get_user_by_id(db, UUID(user_id))
    if not user:
        raise UnauthorizedError("User not found")
    return UserResponse(
        id=user.id,
        email=user.email,
        role=user.role.value,
        tenant_id=user.tenant_id,
        branch_id=user.branch_id,
        is_active=user.is_active,
        ban_until=user.ban_until,
        ban_reason=user.ban_reason,
    )
