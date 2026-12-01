import os
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db_url import async_db_url

settings = get_settings()

_url, _connect_args = async_db_url(settings.DATABASE_URL)

# En serverless (Vercel) cada instancia es efímera: un pool persistente deja
# conexiones colgadas en Postgres. NullPool abre y cierra por request.
_SERVERLESS = bool(os.getenv("VERCEL"))

if _SERVERLESS:
    engine = create_async_engine(
        _url,
        echo=False,
        poolclass=NullPool,
        connect_args=_connect_args,
    )
else:
    engine = create_async_engine(
        _url,
        echo=settings.APP_ENV == "development",
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        connect_args=_connect_args,
    )

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency para FastAPI."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
