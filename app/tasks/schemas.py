"""Pydantic request/response schemas for the tasks API."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.tasks.models import TaskStatus


class TaskCreateRequest(BaseModel):
    model_config = {"str_strip_whitespace": True}

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus
    start_date: date
    end_date: date
    assignee_id: UUID


class TaskUpdateRequest(BaseModel):
    model_config = {"str_strip_whitespace": True}

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus | None = None
    start_date: date | None = None
    end_date: date | None = None
    assignee_id: UUID | None = None


class TaskView(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    name: str
    description: str | None
    status: TaskStatus
    start_date: date
    end_date: date
    assignee_id: UUID
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    items: list[TaskView]
    total: int
    limit: int
    offset: int


class DeletionAck(BaseModel):
    detail: str = "Task deleted."
