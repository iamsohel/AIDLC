"""Tasks API router — 5 CRUD endpoints, deny-by-default (SECURITY-08, NFR-12).

The assignee-or-admin authorization check (BR-32) lives in TaskService, not
here (Application Design Q2=A) — this router applies only authentication.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.tasks.schemas import (
    DeletionAck,
    TaskCreateRequest,
    TaskListResponse,
    TaskUpdateRequest,
    TaskView,
)
from app.tasks.service import TaskService

router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(get_current_user)])


@router.post("", response_model=TaskView, status_code=201)
async def create_task(
    payload: TaskCreateRequest, service: TaskService = Depends(TaskService)
) -> TaskView:
    task = await service.create(
        payload.name,
        payload.description,
        payload.status,
        payload.start_date,
        payload.end_date,
        payload.assignee_id,
    )
    return TaskView.model_validate(task)


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: TaskService = Depends(TaskService),
) -> TaskListResponse:
    items, total = await service.list(limit=limit, offset=offset)
    return TaskListResponse(
        items=[TaskView.model_validate(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.get("/{task_id}", response_model=TaskView)
async def get_task(task_id: UUID, service: TaskService = Depends(TaskService)) -> TaskView:
    task = await service.get(task_id)
    return TaskView.model_validate(task)


@router.patch("/{task_id}", response_model=TaskView)
async def update_task(
    task_id: UUID,
    payload: TaskUpdateRequest,
    user: User = Depends(get_current_user),
    service: TaskService = Depends(TaskService),
) -> TaskView:
    task = await service.update(
        task_id,
        user,
        name=payload.name,
        description=payload.description,
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
        assignee_id=payload.assignee_id,
    )
    return TaskView.model_validate(task)


@router.delete("/{task_id}", response_model=DeletionAck)
async def delete_task(
    task_id: UUID, user: User = Depends(get_current_user), service: TaskService = Depends(TaskService)
) -> DeletionAck:
    await service.delete(task_id, user)
    return DeletionAck()
