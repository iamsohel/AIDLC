"""Pydantic request/response schemas for the auth API.

Added incrementally, one set per story — see
aidlc-docs/construction/plans/auth-api-code-generation-plan.md (Steps 9-29).
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    password: str = Field(min_length=8)


class UserPublic(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    email: str
    first_name: str
    last_name: str


class SigninRequest(BaseModel):
    email: EmailStr
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str


class RefreshRequest(BaseModel):
    refresh_token: str


class GenericAck(BaseModel):
    """Deliberately generic acknowledgement — same shape/content regardless
    of whether the underlying operation actually did anything (BR-9)."""

    detail: str = "If the request is valid, it has been processed."


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    reset_token: str
    new_password: str = Field(min_length=8)
