"""Tests for LoginAuditLogRepository (SCRUM-59/60)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.audit.models import LoginAuditEventType, LoginAuditLog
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
    """BR-27. Explicit, distinct occurred_at values (rather than relying on
    wall-clock timing across a tight loop of repo.create() calls) so the
    ordering assertion is deterministic regardless of clock resolution."""
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for i in range(3):
        row = LoginAuditLog(
            event_type=LoginAuditEventType.SIGNIN_SUCCESS,
            email=f"order-{i + 1}@example.com",
            user_id=None,
            ip_address="127.0.0.1",
            occurred_at=base + timedelta(minutes=i),
        )
        db_session.add(row)
    await db_session.commit()

    repo = LoginAuditLogRepository(db_session)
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
