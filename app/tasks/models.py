"""SQLModel ORM model: Task.

Field definitions per aidlc-docs/construction/auth-api/functional-design/domain-entities.md.
"""

from __future__ import annotations

import enum
from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_TZ_COLUMN = DateTime(timezone=True)


class TaskStatus(str, enum.Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    CANCELLED = "CANCELLED"


class Task(SQLModel, table=True):
    __tablename__ = "task"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(nullable=False, max_length=200)
    description: str | None = Field(default=None, nullable=True, max_length=2000)
    status: TaskStatus = Field(nullable=False)
    start_date: date = Field(nullable=False)
    end_date: date = Field(nullable=False)
    assignee_id: UUID = Field(foreign_key="user.id", nullable=False)
    created_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)
    updated_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)
