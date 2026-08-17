"""Self-service users API router — acts on the authenticated caller's own account."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.users.schemas import DeactivationAck, UserProfile, UserUpdateRequest
from app.users.service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfile)
async def get_my_profile(user: User = Depends(get_current_user)) -> UserProfile:
    return UserProfile.model_validate(user)


@router.patch("/me", response_model=UserProfile)
async def update_my_profile(
    payload: UserUpdateRequest,
    user: User = Depends(get_current_user),
    service: UserService = Depends(UserService),
) -> UserProfile:
    updated = await service.update_own_profile(
        user, payload.first_name, payload.last_name, payload.email, payload.date_of_birth
    )
    return UserProfile.model_validate(updated)


@router.delete("/me", response_model=DeactivationAck)
async def deactivate_my_account(
    user: User = Depends(get_current_user), service: UserService = Depends(UserService)
) -> DeactivationAck:
    await service.deactivate_own_account(user)
    return DeactivationAck()
