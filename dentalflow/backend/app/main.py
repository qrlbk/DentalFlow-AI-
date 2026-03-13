from contextlib import asynccontextmanager
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .core.rate_limit import _get_client_ip, is_rate_limited
from .core.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from .api.v1.router import api_router


from .core.logging_config import setup_logging

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)


def _is_origin_allowed(origin: str) -> bool:
    if not origin:
        return False
    if origin in settings.cors_origins:
        return True
    # Allow localhost / 127.0.0.1 with any port in development
    if settings.environment == "development":
        if origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"):
            return True
    return False


def _skip_rate_limit(path: str) -> bool:
    """Don't rate-limit health, auth (login/register/refresh/etc), or widget init."""
    if path == "/health":
        return True
    if path.startswith("/api/v1/auth"):
        return True
    if path == "/api/v1/widget/init":
        return True
    return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit requests per IP; skip OPTIONS, health, auth, widget init. Returns 429 when exceeded."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS" or _skip_rate_limit(request.url.path):
            return await call_next(request)
        key = _get_client_ip(request)
        limited, retry_after = is_rate_limited(
            key,
            max_requests=settings.rate_limit_requests,
            window_seconds=float(settings.rate_limit_window_seconds),
        )
        if limited:
            return Response(
                status_code=429,
                content=b'{"detail":"Too Many Requests"}',
                headers={
                    "Retry-After": str(retry_after),
                    "Content-Type": "application/json",
                },
            )
        return await call_next(request)


class PreflightMiddleware(BaseHTTPMiddleware):
    """Respond 200 to OPTIONS (CORS preflight) so preflight never gets 400/405."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS":
            origin = request.headers.get("origin", "")
            if _is_origin_allowed(origin):
                return Response(
                    status_code=200,
                    headers={
                        "Access-Control-Allow-Origin": origin,
                        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
                        "Access-Control-Allow-Headers": "*",
                        "Access-Control-Allow-Credentials": "true",
                        "Access-Control-Max-Age": "86400",
                    },
                )
        return await call_next(request)


# In development, allow any localhost port so CORS works regardless of exact origin
_cors_origins = settings.cors_origins
_cors_regex = None
if settings.environment == "development":
    _cors_regex = r"http://(localhost|127\.0\.0\.1)(:\d+)?"

app.add_middleware(PreflightMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.exception_handler(AppException)(app_exception_handler)
app.exception_handler(RequestValidationError)(validation_exception_handler)


def _cors_headers_for_request(request: Request) -> dict:
    """CORS headers so error responses (e.g. 500) are readable by the frontend."""
    origin = request.headers.get("origin", "")
    if not _is_origin_allowed(origin):
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Ensure CORS headers are present on 500 responses."""
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers=_cors_headers_for_request(request),
    )

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"status": "ok", "app": settings.app_name}
