"""Pydantic request/response schemas for the users API (self-service + admin)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

_MAX_DATE_OF_BIRTH_AGE_YEARS = 120


def _validate_date_of_birth(value: date | None) -> date | None:
    """BR-17: must not be in the future, and no more than 120 years in the past."""
    if value is None:
        return value
    today = datetime.now(timezone.utc).date()
    if value > today:
        raise ValueError("date_of_birth must not be in the future")
    if value < today - timedelta(days=_MAX_DATE_OF_BIRTH_AGE_YEARS * 365.25):
        raise ValueError(f"date_of_birth must not be more than {_MAX_DATE_OF_BIRTH_AGE_YEARS} years in the past")
    return value


class UserProfile(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    email: str
    first_name: str
    last_name: str
    date_of_birth: date | None = None
    created_at: datetime
    updated_at: datetime


class UserUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1)
    last_name: str | None = Field(default=None, min_length=1)
    email: EmailStr | None = None
    date_of_birth: date | None = None

    _validate_date_of_birth = field_validator("date_of_birth")(_validate_date_of_birth)


class DeactivationAck(BaseModel):
    detail: str = "Account deactivated."


class AdminUserView(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    email: str
    first_name: str
    last_name: str
    date_of_birth: date | None
    is_admin: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseModel):
    items: list[AdminUserView]
    total: int
    limit: int
    offset: int
