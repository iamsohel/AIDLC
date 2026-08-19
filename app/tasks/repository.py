"""Data access layer for Task.

No business logic here — pure data access (repository pattern per
aidlc-docs/inception/application-design/component-methods.md).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID

from sqlmodel import delete, desc, func, select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.tasks.models import Task, TaskStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        name: str,
        description: str | None,
        status: TaskStatus,
        start_date: date,
        end_date: date,
        assignee_id: UUID,
    ) -> Task:
        task = Task(
            name=name,
            description=description,
            status=status,
            start_date=start_date,
            end_date=end_date,
            assignee_id=assignee_id,
        )
        self._session.add(task)
        await self._session.flush()
        return task

    async def get_by_id(self, task_id: UUID) -> Task | None:
        return await self._session.get(Task, task_id)

    async def list_paginated(self, limit: int, offset: int) -> list[Task]:
        result = await self._session.exec(
            select(Task).order_by(desc(Task.created_at)).offset(offset).limit(limit)
        )
        return list(result.all())

    async def count(self) -> int:
        result = await self._session.exec(select(func.count()).select_from(Task))
        return result.one()

    async def update(self, task_id: UUID, **fields: object) -> None:
        values: dict[str, object] = {"updated_at": _utcnow(), **fields}
        await self._session.exec(update(Task).where(Task.id == task_id).values(**values))

    async def delete(self, task_id: UUID) -> None:
        await self._session.exec(delete(Task).where(Task.id == task_id))
