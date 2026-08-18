"""Tests for LoginAuditLogRepository (SCRUM-59/60)."""

from __future__ import annotations

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.audit.models import LoginAuditEventType
from app.audit.repository import LoginAuditLogRepository


@pytest.mark.asyncio
async def test_create_persists_row(db_session: AsyncSession) -> None:
    repo = LoginAuditLogRepository(db_session)
    row = await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, "repo-test@example.com", None, "127.0.0.1")
    await db_session.commit()

    assert row.id is not None
    assert row.event_type == LoginAuditEventType.SIGNIN_SUCCESS
    assert row.email == "repo-test@example.com"


@pytest.mark.asyncio
async def test_create_allows_null_user_id(db_session: AsyncSession) -> None:
    repo = LoginAuditLogRepository(db_session)
    row = await repo.create(LoginAuditEventType.SIGNIN_FAILURE, "unknown@example.com", None, "127.0.0.1")
    await db_session.commit()

    assert row.user_id is None


@pytest.mark.asyncio
async def test_list_recent_orders_most_recent_first(db_session: AsyncSession) -> None:
    """BR-27."""
    repo = LoginAuditLogRepository(db_session)
    await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, "order-1@example.com", None, "127.0.0.1")
    await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, "order-2@example.com", None, "127.0.0.1")
    await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, "order-3@example.com", None, "127.0.0.1")
    await db_session.commit()

    rows = await repo.list_recent(limit=10, offset=0)
    emails = [row.email for row in rows if row.email.startswith("order-")]
    assert emails == ["order-3@example.com", "order-2@example.com", "order-1@example.com"]


@pytest.mark.asyncio
async def test_list_recent_respects_limit_and_offset(db_session: AsyncSession) -> None:
    repo = LoginAuditLogRepository(db_session)
    for i in range(5):
        await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, f"page-{i}@example.com", None, "127.0.0.1")
    await db_session.commit()

    page = await repo.list_recent(limit=2, offset=1)
    assert len(page) == 2


@pytest.mark.asyncio
async def test_count_reflects_total_rows(db_session: AsyncSession) -> None:
    repo = LoginAuditLogRepository(db_session)
    assert await repo.count() == 0

    await repo.create(LoginAuditEventType.SIGNIN_SUCCESS, "count-test@example.com", None, "127.0.0.1")
    await db_session.commit()

    assert await repo.count() == 1
