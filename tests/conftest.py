"""Shared pytest fixtures: test DB engine/session, httpx AsyncClient against the ASGI app.

Test isolation strategy: a dedicated `auth_api_test` database, with the async
engine created fresh per test function (asyncpg connection pools are bound to
the event loop they were created in, so a module/session-scoped engine breaks
under pytest-asyncio's per-test event loop). Schema creation via
`metadata.create_all` is idempotent (checkfirst=True), so recreating it per
test is cheap and safe; all tables are truncated after each test too.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import SQLModel, text
from sqlmodel.ext.asyncio.session import AsyncSession

os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-use-only")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test"
)
# SMTP is a hard startup dependency (NFR Requirements Clarification Q1=B) —
# tests never send real email (EmailSender is mocked/faked wherever exercised)
# but Settings still requires these to be present for the app to import.
os.environ.setdefault("SMTP_HOST", "localhost")
os.environ.setdefault("SMTP_PORT", "25")
os.environ.setdefault("SMTP_USERNAME", "test-smtp-user")
os.environ.setdefault("SMTP_PASSWORD", "test-smtp-password")
os.environ.setdefault("SMTP_FROM_ADDRESS", "noreply@example.com")

from app.audit import models as audit_models  # noqa: E402,F401  (registers LoginAuditLog)
from app.auth import models  # noqa: E402,F401  (registers tables with SQLModel.metadata)
from app.tasks import models as tasks_models  # noqa: E402,F401  (registers Task)
from app.db import get_session  # noqa: E402
from app.main import app  # noqa: E402

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test"
)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(
        TEST_DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"server_settings": {"timezone": "UTC"}},
    )
    try:
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)

        session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with session_factory() as session:
            yield session
            await session.rollback()
            for table in reversed(SQLModel.metadata.sorted_tables):
                await session.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))
            await session.commit()
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.pop(get_session, None)


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> None:
    """Rate limiters are in-memory module-level state; reset between tests."""
    from app.rate_limiter import forgot_password_account_limiter, limiter, signin_account_limiter

    limiter.reset()
    signin_account_limiter._hits.clear()
    forgot_password_account_limiter._hits.clear()
