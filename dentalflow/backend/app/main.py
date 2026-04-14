from contextlib import asynccontextmanager
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from secrets import compare_digest

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .core.config import settings
from .core.redis_client import init_redis, close_redis, get_redis
from .core.rate_limit import (
    is_rate_limited,
    is_rate_limited_redis,
    resolve_rate_limit_target,
)
from .core.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from .api.v1.router import api_router
from .core.database import async_session_factory

from .core.logging_config import setup_logging
from .core.circuit_breaker import collect_circuit_breaker_metrics
from .core.security import decode_token
import logging as _logging

setup_logging()
_logger = _logging.getLogger(__name__)


class RLSTenantMiddleware(BaseHTTPMiddleware):
    """Set request.state.tenant_id from JWT for RLS (app.current_tenant_id)."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request.state.tenant_id = None
        raw = request.cookies.get(settings.auth_cookie_access_name) or request.headers.get("Authorization", "").replace("Bearer ", "")
        if raw:
            try:
                payload = decode_token(raw)
                if payload and payload.get("type") == "access":
                    request.state.tenant_id = payload.get("tenant_id")
            except Exception:
                _logger.debug("RLS middleware: failed to decode token", exc_info=True)
        return await call_next(request)


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Add request_id to request.state and structlog context for correlation."""

    async def dispatch(self, request: Request, call_next) -> Response:
        import uuid
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        try:
            import structlog.contextvars as cv
            cv.bind_contextvars(request_id=request_id)
        except (AttributeError, TypeError):
            pass  # structlog version without bind_contextvars
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            try:
                import structlog.contextvars as cv
                cv.clear_contextvars()
            except (AttributeError, TypeError):
                pass


def _init_sentry():
    if settings.sentry_dsn:
        try:
            import sentry_sdk
            sentry_sdk.init(
                dsn=settings.sentry_dsn,
                environment=settings.environment,
                traces_sample_rate=0.1,
                send_default_pii=False,
            )
            _logger.info("Sentry initialized (env=%s)", settings.environment)
        except ImportError:
            _logger.warning("sentry_sdk not installed — skipping Sentry init")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _init_sentry()
    redis = await init_redis(settings.redis_url)
    app.state.redis = redis
    yield
    await close_redis()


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


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Redis sliding-window limits: auth-sensitive and widget groups by IP; default API uses per-user quota when JWT is valid (else IP), so dashboards do not share one 200/min counter."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        resolved = resolve_rate_limit_target(request, path)
        if resolved is None:
            return await call_next(request)
        key, max_requests, window_seconds = resolved
        redis = getattr(request.app.state, "redis", None)
        if redis is not None:
            limited, retry_after = await is_rate_limited_redis(
                redis, key, max_requests, float(window_seconds)
            )
        else:
            limited, retry_after = is_rate_limited(key, max_requests, float(window_seconds))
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

app.add_middleware(RequestIdMiddleware)
app.add_middleware(RLSTenantMiddleware)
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

async def _app_exception_handler_with_cors(request: Request, exc: AppException) -> JSONResponse:
    response = await app_exception_handler(request, exc)
    for k, v in _cors_headers_for_request(request).items():
        response.headers[k] = v
    return response


app.exception_handler(AppException)(_app_exception_handler_with_cors)


async def _validation_exception_handler_with_cors(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    response = await validation_exception_handler(request, exc)
    for k, v in _cors_headers_for_request(request).items():
        response.headers[k] = v
    return response


app.exception_handler(RequestValidationError)(_validation_exception_handler_with_cors)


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
    """Ensure CORS headers are present on 500 responses and log the real error."""
    _logger.exception("Unhandled exception: %s", exc)
    detail = "Internal server error"
    if settings.debug or settings.environment == "development":
        detail = f"{type(exc).__name__}: {exc!s}"
    return JSONResponse(
        status_code=500,
        content={"detail": detail},
        headers=_cors_headers_for_request(request),
    )

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health(request: Request):
    db_ok = False
    redis_ok = False
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        _logger.warning("Health check: DB connectivity failed", exc_info=True)
    try:
        redis = getattr(request.app.state, "redis", None)
        if redis is not None:
            await redis.ping()
            redis_ok = True
    except Exception:
        _logger.warning("Health check: Redis connectivity failed", exc_info=True)
    if db_ok and redis_ok:
        return {"status": "healthy", "app": settings.app_name, "db": "ok", "redis": "ok"}
    return JSONResponse(
        status_code=503,
        content={
            "status": "unhealthy",
            "app": settings.app_name,
            "db": "ok" if db_ok else "error",
            "redis": "ok" if redis_ok else "error",
        },
    )


@app.get("/metrics")
async def metrics(request: Request):
    """Prometheus-compatible metrics. Protected when METRICS_TOKEN is set."""
    tok = (settings.metrics_token or "").strip()
    if tok:
        auth = request.headers.get("Authorization") or ""
        bearer = auth[7:] if auth.startswith("Bearer ") else ""
        header_tok = request.headers.get("X-Metrics-Token") or ""
        ok = False
        if bearer and len(bearer) == len(tok) and compare_digest(bearer, tok):
            ok = True
        elif header_tok and len(header_tok) == len(tok) and compare_digest(header_tok, tok):
            ok = True
        if not ok:
            return JSONResponse(status_code=403, content={"detail": "Forbidden", "code": "metrics_auth"})

    from prometheus_client import REGISTRY, generate_latest, CONTENT_TYPE_LATEST

    collect_circuit_breaker_metrics()
    output = generate_latest(REGISTRY)
    return Response(content=output, media_type=CONTENT_TYPE_LATEST)
