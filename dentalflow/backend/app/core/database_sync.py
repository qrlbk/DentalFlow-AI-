"""Sync database session for Celery workers."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings
from app.core.database import Base

sync_engine = create_engine(
    settings.database_url_sync,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=5,
)
SyncSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)


def get_sync_session() -> Session:
    return SyncSessionLocal()
