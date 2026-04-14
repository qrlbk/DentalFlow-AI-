import uuid
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from starlette.requests import Request

from .config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def apply_rls_tenant(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Set PostgreSQL session variable for RLS policies (matches get_db behavior)."""
    tid_str = str(tenant_id)
    try:
        uuid.UUID(tid_str)
    except (ValueError, TypeError):
        return
    await session.execute(text(f"SET LOCAL app.current_tenant_id = '{tid_str}'"))


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            tenant_id = getattr(request.state, "tenant_id", None)
            if tenant_id is not None:
                tid_str = str(tenant_id)
                try:
                    uuid.UUID(tid_str)
                except (ValueError, TypeError):
                    tid_str = ""
                if tid_str:
                    # SET LOCAL does not accept bound parameters in PostgreSQL; use literal.
                    await session.execute(text(f"SET LOCAL app.current_tenant_id = '{tid_str}'"))
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
