"""Async SQLAlchemy engine and session factory.

Pool configuration per aidlc-docs/construction/auth-api/nfr-design/nfr-design-patterns.md:
pool_size=5, pool_pre_ping=True (proactively detects stale local Postgres connections).
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    pool_size=5,
    pool_pre_ping=True,
    # Force the Postgres session timezone to UTC: asyncpg otherwise returns
    # timestamptz values converted to the server's local session timezone
    # (and SQLAlchemy strips tzinfo on the way back), silently corrupting
    # any datetime read back from the DB by the server's UTC offset.
    connect_args={"server_settings": {"timezone": "UTC"}},
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session
