"""Admin users API router — acts on any user account."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_admin_user
from app.users.schemas import AdminUserView, DeactivationAck, UserListResponse, UserUpdateRequest
from app.users.service import UserService

router = APIRouter(prefix="/admin/users", tags=["admin-users"], dependencies=[Depends(get_current_admin_user)])


@router.get("", response_model=UserListResponse)
async def list_users(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: UserService = Depends(UserService),
) -> UserListResponse:
    items, total = await service.list_users(limit=limit, offset=offset)
    return UserListResponse(
        items=[AdminUserView.model_validate(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.get("/{user_id}", response_model=AdminUserView)
async def get_user(user_id: UUID, service: UserService = Depends(UserService)) -> AdminUserView:
    user = await service.get_user(user_id)
    return AdminUserView.model_validate(user)


@router.patch("/{user_id}", response_model=AdminUserView)
async def update_user(
    user_id: UUID, payload: UserUpdateRequest, service: UserService = Depends(UserService)
) -> AdminUserView:
    updated = await service.update_user(
        user_id, payload.first_name, payload.last_name, payload.email, payload.date_of_birth
    )
    return AdminUserView.model_validate(updated)


@router.delete("/{user_id}", response_model=DeactivationAck)
async def deactivate_user(user_id: UUID, service: UserService = Depends(UserService)) -> DeactivationAck:
    await service.deactivate_user(user_id)
    return DeactivationAck()
