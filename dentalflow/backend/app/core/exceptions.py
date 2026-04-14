from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        detail: Any = None,
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found", detail: Any = None):
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class ForbiddenError(AppException):
    def __init__(self, message: str = "Forbidden", detail: Any = None):
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN, detail=detail)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Unauthorized", detail: Any = None):
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


class TenantIsolationError(AppException):
    def __init__(self, message: str = "Access denied: tenant isolation violation"):
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN)


class ConflictError(AppException):
    def __init__(self, message: str = "Conflict", detail: Any = None):
        super().__init__(message, status_code=status.HTTP_409_CONFLICT, detail=detail)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "error_detail": exc.detail,
            "code": "app_exception",
        },
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors(), "code": "validation_error"},
    )
