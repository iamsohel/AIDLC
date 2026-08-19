"""TaskService — sole orchestrator for the Tasks CRUD feature.

Per Application Design Q2=A: the assignee-or-admin authorization check
(BR-32) lives here, not in a router dependency, since it needs the specific
fetched task (which router-level pure-role dependencies like
get_current_admin_user don't need). Date-range (BR-29) and assignee (BR-30)
validation also live here rather than in Pydantic validators, since both
need either the existing record (partial PATCH merge) or a DB lookup
(assignee existence) — neither of which a stateless schema validator can do.
"""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import ForbiddenError, InvalidAssigneeError, InvalidDateRangeError, TaskNotFoundError
from app.auth.models import User
from app.auth.repository import UserRepository
from app.db import get_session
from app.tasks.models import Task, TaskStatus
from app.tasks.repository import TaskRepository


class TaskService:
    def __init__(self, session: AsyncSession = Depends(get_session)) -> None:
        self._session = session
        self._tasks = TaskRepository(session)
        self._users = UserRepository(session)

    async def _validate_assignee(self, assignee_id: UUID) -> None:
        """BR-30: assignee_id must reference an existing, non-deleted user."""
        assignee = await self._users.get_by_id(assignee_id)
        if assignee is None or assignee.deleted_at is not None:
            raise InvalidAssigneeError(f"No active user with id {assignee_id}")

    def _validate_date_range(self, start_date: date, end_date: date) -> None:
        """BR-29."""
        if end_date < start_date:
            raise InvalidDateRangeError("end_date must be on or after start_date")

    async def create(
        self,
        name: str,
        description: str | None,
        status: TaskStatus,
        start_date: date,
        end_date: date,
        assignee_id: UUID,
    ) -> Task:
        await self._validate_assignee(assignee_id)
        self._validate_date_range(start_date, end_date)

        task = await self._tasks.create(
            name=name,
            description=description,
            status=status,
            start_date=start_date,
            end_date=end_date,
            assignee_id=assignee_id,
        )
        await self._session.commit()
        return task

    async def list(self, limit: int, offset: int) -> tuple[list[Task], int]:
        """BR-31: unrestricted read, no authorization beyond authentication."""
        items = await self._tasks.list_paginated(limit=limit, offset=offset)
        total = await self._tasks.count()
        return items, total

    async def get(self, task_id: UUID) -> Task:
        """BR-31: unrestricted read, no authorization beyond authentication."""
        task = await self._tasks.get_by_id(task_id)
        if task is None:
            raise TaskNotFoundError(f"No task with id {task_id}")
        return task

    def _check_assignee_or_admin(self, task: Task, current_user: User) -> None:
        """BR-32. Called only after existence is confirmed (not-found takes
        precedence over authorization, per BR-32/nfr-design-patterns.md)."""
        if current_user.id != task.assignee_id and not current_user.is_admin:
            raise ForbiddenError("Only the task's assignee or an admin may perform this action")

    async def update(
        self,
        task_id: UUID,
        current_user: User,
        name: str | None = None,
        description: str | None = None,
        status: TaskStatus | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        assignee_id: UUID | None = None,
    ) -> Task:
        task = await self.get(task_id)
        self._check_assignee_or_admin(task, current_user)

        if assignee_id is not None:
            await self._validate_assignee(assignee_id)

        if start_date is not None or end_date is not None:
            self._validate_date_range(start_date or task.start_date, end_date or task.end_date)

        values: dict[str, object] = {}
        if name is not None:
            values["name"] = name
        if description is not None:
            values["description"] = description
        if status is not None:
            values["status"] = status
        if start_date is not None:
            values["start_date"] = start_date
        if end_date is not None:
            values["end_date"] = end_date
        if assignee_id is not None:
            values["assignee_id"] = assignee_id

        await self._tasks.update(task_id, **values)
        await self._session.commit()
        await self._session.refresh(task)
        return task

    async def delete(self, task_id: UUID, current_user: User) -> None:
        task = await self.get(task_id)
        self._check_assignee_or_admin(task, current_user)

        await self._tasks.delete(task_id)
        await self._session.commit()
