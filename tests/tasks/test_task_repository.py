"""Tests for TaskRepository (SCRUM-73)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.repository import UserRepository
from app.tasks.models import Task, TaskStatus
from app.tasks.repository import TaskRepository


async def _create_assignee(session: AsyncSession, email: str):
    return await UserRepository(session).create(
        email=email, first_name="A", last_name="B", password_hash="not-a-real-hash"
    )


@pytest.mark.asyncio
async def test_create_persists_row(db_session: AsyncSession) -> None:
    assignee = await _create_assignee(db_session, "repo-task-1@example.com")
    repo = TaskRepository(db_session)

    task = await repo.create(
        "Write docs", "A description", TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )
    await db_session.commit()

    assert task.id is not None
    assert task.name == "Write docs"
    assert task.status == TaskStatus.TODO
    assert task.assignee_id == assignee.id


@pytest.mark.asyncio
async def test_get_by_id_returns_none_when_missing(db_session: AsyncSession) -> None:
    from uuid import uuid4

    repo = TaskRepository(db_session)
    assert await repo.get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_list_paginated_orders_most_recently_created_first(db_session: AsyncSession) -> None:
    """Explicit, distinct created_at values (rather than relying on wall-clock
    timing across a tight loop of repo.create() calls) so the ordering
    assertion is deterministic regardless of clock resolution."""
    assignee = await _create_assignee(db_session, "repo-task-2@example.com")
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for i in range(3):
        task = Task(
            name=f"Task {i}",
            status=TaskStatus.TODO,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 5),
            assignee_id=assignee.id,
            created_at=base + timedelta(minutes=i),
        )
        db_session.add(task)
    await db_session.commit()

    repo = TaskRepository(db_session)
    rows = await repo.list_paginated(limit=10, offset=0)
    names = [row.name for row in rows]
    assert names == ["Task 2", "Task 1", "Task 0"]


@pytest.mark.asyncio
async def test_count_reflects_total_rows(db_session: AsyncSession) -> None:
    assignee = await _create_assignee(db_session, "repo-task-3@example.com")
    repo = TaskRepository(db_session)
    assert await repo.count() == 0

    await repo.create("Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id)
    await db_session.commit()

    assert await repo.count() == 1


@pytest.mark.asyncio
async def test_update_modifies_only_provided_fields(db_session: AsyncSession) -> None:
    assignee = await _create_assignee(db_session, "repo-task-4@example.com")
    repo = TaskRepository(db_session)
    task = await repo.create(
        "Original", "Original desc", TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )
    task_id = task.id  # captured before expire_all() below invalidates `task`'s loaded attributes
    await db_session.commit()

    await repo.update(task_id, status=TaskStatus.DONE)
    await db_session.commit()
    db_session.expire_all()

    updated = (await db_session.exec(select(Task).where(Task.id == task_id))).one()
    assert updated.status == TaskStatus.DONE
    assert updated.name == "Original"


@pytest.mark.asyncio
async def test_delete_removes_row(db_session: AsyncSession) -> None:
    assignee = await _create_assignee(db_session, "repo-task-5@example.com")
    repo = TaskRepository(db_session)
    task = await repo.create("Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id)
    await db_session.commit()

    await repo.delete(task.id)
    await db_session.commit()

    assert await repo.get_by_id(task.id) is None
