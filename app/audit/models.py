"""SQLModel ORM model: LoginAuditLog.

Field definitions per aidlc-docs/construction/auth-api/functional-design/domain-entities.md.
"""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_TZ_COLUMN = DateTime(timezone=True)


class LoginAuditEventType(str, enum.Enum):
    SIGNIN_SUCCESS = "SIGNIN_SUCCESS"
    SIGNIN_FAILURE = "SIGNIN_FAILURE"
    LOGOUT_SUCCESS = "LOGOUT_SUCCESS"
    LOGOUT_FAILURE = "LOGOUT_FAILURE"


class LoginAuditLog(SQLModel, table=True):
    __tablename__ = "loginauditlog"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    event_type: LoginAuditEventType = Field(nullable=False)
    email: str = Field(nullable=False, max_length=320)
    user_id: UUID | None = Field(default=None, foreign_key="user.id", nullable=True)
    ip_address: str = Field(nullable=False, max_length=45)
    occurred_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)
