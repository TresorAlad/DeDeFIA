from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


settings = get_settings()

is_sqlite = settings.database_url.startswith("sqlite")

if is_sqlite:
    engine = create_async_engine(
        settings.database_url,
        echo=False,
    )
    read_engine = engine
else:
    # Neon (serverless) coupe les connexions inactives. On utilise pool_recycle court (180 s).
    engine = create_async_engine(
        settings.database_url,
        echo=False,
        pool_recycle=180,
        pool_size=10,
        max_overflow=20,
    )
    # Moteur en AUTOCOMMIT pour les endpoints en lecture seule
    read_engine = engine.execution_options(isolation_level="AUTOCOMMIT")

SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
ReadSessionLocal = async_sessionmaker(read_engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


async def get_db_ro() -> AsyncGenerator[AsyncSession, None]:
    """Session en lecture seule (AUTOCOMMIT) pour les endpoints GET."""
    async with ReadSessionLocal() as session:
        yield session
