from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = "DentalFlow AI"
    debug: bool = False
    environment: str = "development"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/dentalflow"

    @property
    def database_url_sync(self) -> str:
        """Sync URL for Celery workers (psycopg2)."""
        if "+asyncpg" in self.database_url:
            return self.database_url.replace("+asyncpg", "+psycopg2", 1)
        return self.database_url

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"

    # JWT (use separate secrets per token type in production)
    jwt_secret_key: str = "change-me-in-production"
    jwt_refresh_secret: str = ""
    jwt_widget_secret: str = ""
    jwt_reset_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    @model_validator(mode="after")
    def validate_jwt_and_fallback_secrets(self):
        if self.environment == "production" and self.jwt_secret_key == "change-me-in-production":
            raise ValueError("jwt_secret_key must be set in production (cannot use default)")
        if self.jwt_refresh_secret and self.jwt_widget_secret and self.jwt_reset_secret:
            return self
        data = self.model_dump()
        if not data.get("jwt_refresh_secret"):
            data["jwt_refresh_secret"] = self.jwt_secret_key
        if not data.get("jwt_widget_secret"):
            data["jwt_widget_secret"] = self.jwt_secret_key
        if not data.get("jwt_reset_secret"):
            data["jwt_reset_secret"] = self.jwt_secret_key
        return type(self)(**data)

    # CORS
    cors_origins: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    # WhatsApp (e.g. Twilio / 360dialog)
    whatsapp_api_url: str = ""
    whatsapp_api_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_app_secret: str = ""  # For X-Hub-Signature-256 verification
    whatsapp_verify_token: str = ""  # For Meta webhook URL verification challenge

    # WhatsApp Web (Baileys bridge) — unofficial, for local/testing only
    whatsapp_web_bridge_url: str = ""  # e.g. http://whatsapp-web-bridge:3001
    whatsapp_web_bridge_secret: str = ""  # X-Bridge-Secret for POST /send on bridge
    whatsapp_web_inbound_secret: str = ""  # X-WhatsApp-Web-Secret from bridge -> backend
    # Must match `phone_number_id` in active tenant WhatsApp integration (for tenant routing)
    whatsapp_web_phone_number_id: str = ""
    # Bridge calls GET /integrations/whatsapp-web/bridge-config with X-WhatsApp-Web-Setup to fetch secrets + pid
    whatsapp_web_bridge_setup_token: str = ""

    # Email inbound webhook auth (Bearer token or leave empty to skip in dev)
    email_inbound_webhook_secret: str = ""

    # LLM
    openai_api_key: str = ""
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    openai_timeout_seconds: float = 30.0

    # Speech-to-text (OpenAI /v1/audio/transcriptions; same API key as LLM)
    transcription_model: str = "gpt-4o-mini-transcribe"
    transcription_max_bytes: int = 25 * 1024 * 1024  # OpenAI cap ~25 MB
    transcription_timeout_seconds: float = 120.0

    # Email (optional)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@dentalflow.ai"

    # Rate limiting (Redis-based; auth and widget have stricter limits)
    # IP bucket for unauthenticated / invalid token on "default" API group (SPA can burst)
    rate_limit_requests: int = 600
    rate_limit_window_seconds: int = 60
    # Logged-in users: per user_id, avoids one IP / NAT starving the whole office + dashboard burst
    rate_limit_authenticated_requests: int = 8000
    rate_limit_authenticated_window_seconds: int = 60
    rate_limit_auth_requests: int = 10
    rate_limit_auth_window_seconds: int = 60
    rate_limit_widget_requests: int = 30
    rate_limit_widget_window_seconds: int = 60
    # Comma-separated IPs/CIDRs for trusted proxies (x-forwarded-for); empty = use request.client.host only
    trusted_proxies: str = ""

    # Observability
    sentry_dsn: str = ""
    # If set, GET /metrics requires Authorization: Bearer <token> or X-Metrics-Token: <token>
    metrics_token: str = ""

    # Circuit breaker (fail-fast on flaky providers)
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_open_seconds: int = 60
    # Integrations crypto
    integration_crypto_key: str = ""
    integration_crypto_key_id: str = "k1"

    # Integration job reaper
    integration_job_stuck_seconds: int = 600
    integration_job_reaper_interval_seconds: int = 60

    # Abuse protection (integration webhook endpoints)
    rate_limit_integration_webhook_requests: int = 60
    rate_limit_integration_webhook_window_seconds: int = 60
    integration_webhook_max_jobs_per_request: int = 20
    integration_webhook_max_status_updates_per_request: int = 200

    # Frontend URL (for password reset link, etc.)
    frontend_url: str = "http://localhost:3000"
    # Public backend URL for provider webhooks (must be internet-accessible in production)
    backend_public_url: str = "http://localhost:8000"

    # Auth cookie names (for httpOnly cookie-based auth)
    auth_cookie_access_name: str = "dentalflow_access_token"
    auth_cookie_refresh_name: str = "dentalflow_refresh_token"
    auth_cookie_role_name: str = "dentalflow_role"  # Not httpOnly, for middleware role check

    # Email inbound webhook: tenant ID to receive all inbound (optional; if set, to_email is ignored)
    email_inbound_tenant_id: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
