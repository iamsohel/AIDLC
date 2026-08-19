"""Tests for TaskService (SCRUM-74): assignee/date validation, assignee-or-admin
authorization matrix, not-found-before-authorization ordering.
"""

from __future__ import annotations

from datetime import date
from uuid import uuid4

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import ForbiddenError, InvalidAssigneeError, InvalidDateRangeError, TaskNotFoundError
from app.auth.models import User
from app.auth.repository import UserRepository
from app.tasks.models import TaskStatus
from app.tasks.service import TaskService


async def _create_user(session: AsyncSession, email: str, is_admin: bool = False) -> User:
    user = await UserRepository(session).create(
        email=email, first_name="A", last_name="B", password_hash="not-a-real-hash"
    )
    if is_admin:
        user.is_admin = True
        session.add(user)
        await session.commit()
    return user


@pytest.mark.asyncio
async def test_create_with_valid_assignee_succeeds(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-1@example.com")
    service = TaskService(db_session)

    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    assert task.assignee_id == assignee.id


@pytest.mark.asyncio
async def test_create_with_unknown_assignee_raises(db_session: AsyncSession) -> None:
    service = TaskService(db_session)

    with pytest.raises(InvalidAssigneeError):
        await service.create("Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), uuid4())


@pytest.mark.asyncio
async def test_create_with_deleted_assignee_raises(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-2@example.com")
    await UserRepository(db_session).soft_delete(assignee.id)
    await db_session.commit()
    service = TaskService(db_session)

    with pytest.raises(InvalidAssigneeError):
        await service.create("Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id)


@pytest.mark.asyncio
async def test_create_with_end_date_before_start_date_raises(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-3@example.com")
    service = TaskService(db_session)

    with pytest.raises(InvalidDateRangeError):
        await service.create(
            "Task", None, TaskStatus.TODO, date(2026, 1, 5), date(2026, 1, 1), assignee.id
        )


@pytest.mark.asyncio
async def test_update_by_assignee_succeeds(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-4@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    updated = await service.update(task.id, assignee, status=TaskStatus.DONE)

    assert updated.status == TaskStatus.DONE


@pytest.mark.asyncio
async def test_update_by_admin_succeeds(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-5@example.com")
    admin = await _create_user(db_session, "svc-task-5-admin@example.com", is_admin=True)
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    updated = await service.update(task.id, admin, status=TaskStatus.DONE)

    assert updated.status == TaskStatus.DONE


@pytest.mark.asyncio
async def test_update_by_neither_assignee_nor_admin_raises_forbidden(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-6@example.com")
    other = await _create_user(db_session, "svc-task-6-other@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    with pytest.raises(ForbiddenError):
        await service.update(task.id, other, status=TaskStatus.DONE)


@pytest.mark.asyncio
async def test_update_nonexistent_task_raises_not_found_even_for_arbitrary_caller(
    db_session: AsyncSession,
) -> None:
    """BR-32: not-found is checked before authorization."""
    other = await _create_user(db_session, "svc-task-7@example.com")
    service = TaskService(db_session)

    with pytest.raises(TaskNotFoundError):
        await service.update(uuid4(), other, status=TaskStatus.DONE)


@pytest.mark.asyncio
async def test_update_partial_date_change_validates_against_existing_date(db_session: AsyncSession) -> None:
    """BR-33: changing only end_date must be validated against the existing start_date."""
    assignee = await _create_user(db_session, "svc-task-8@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 10), date(2026, 1, 20), assignee.id
    )

    with pytest.raises(InvalidDateRangeError):
        await service.update(task.id, assignee, end_date=date(2026, 1, 5))


@pytest.mark.asyncio
async def test_update_new_assignee_is_validated(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-9@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    with pytest.raises(InvalidAssigneeError):
        await service.update(task.id, assignee, assignee_id=uuid4())


@pytest.mark.asyncio
async def test_delete_by_assignee_succeeds(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-10@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    await service.delete(task.id, assignee)

    with pytest.raises(TaskNotFoundError):
        await service.get(task.id)


@pytest.mark.asyncio
async def test_delete_by_neither_assignee_nor_admin_raises_forbidden(db_session: AsyncSession) -> None:
    assignee = await _create_user(db_session, "svc-task-11@example.com")
    other = await _create_user(db_session, "svc-task-11-other@example.com")
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    with pytest.raises(ForbiddenError):
        await service.delete(task.id, other)


@pytest.mark.asyncio
async def test_task_with_since_deleted_assignee_still_reads_and_admin_updates_normally(
    db_session: AsyncSession,
) -> None:
    """BR-35: a since-soft-deleted assignee's stale assignee_id is not re-validated
    on an update that doesn't touch assignee_id; the task keeps reading/updating
    normally via an admin (the deleted assignee itself can no longer authenticate)."""
    assignee = await _create_user(db_session, "svc-task-13@example.com")
    admin = await _create_user(db_session, "svc-task-13-admin@example.com", is_admin=True)
    service = TaskService(db_session)
    task = await service.create(
        "Task", None, TaskStatus.TODO, date(2026, 1, 1), date(2026, 1, 5), assignee.id
    )

    await UserRepository(db_session).soft_delete(assignee.id)
    await db_session.commit()

    fetched = await service.get(task.id)
    assert fetched.assignee_id == assignee.id

    updated = await service.update(task.id, admin, status=TaskStatus.DONE)
    assert updated.status == TaskStatus.DONE
    assert updated.assignee_id == assignee.id


@pytest.mark.asyncio
async def test_delete_nonexistent_task_raises_not_found(db_session: AsyncSession) -> None:
    other = await _create_user(db_session, "svc-task-12@example.com")
    service = TaskService(db_session)

    with pytest.raises(TaskNotFoundError):
        await service.delete(uuid4(), other)
