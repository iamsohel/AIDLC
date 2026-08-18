"""Pydantic response schemas for the login audit admin API."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.audit.models import LoginAuditEventType


class LoginAuditLogView(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    event_type: LoginAuditEventType
    email: str
    user_id: UUID | None
    ip_address: str
    occurred_at: datetime


class LoginAuditLogListResponse(BaseModel):
    items: list[LoginAuditLogView]
    total: int
    limit: int
    offset: int
