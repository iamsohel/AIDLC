"""SQLModel ORM models: User, PasswordResetToken, RefreshToken.

Field definitions per aidlc-docs/construction/auth-api/functional-design/domain-entities.md.

All datetime columns are explicitly `TIMESTAMP WITH TIME ZONE` (sa_type
DateTime(timezone=True)) since every value written by the application is
timezone-aware UTC (_utcnow()) — the SQLModel/SQLAlchemy default column type
is a naive TIMESTAMP, which raises on tz-aware input.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_TZ_COLUMN = DateTime(timezone=True)


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(index=True, unique=True, nullable=False, max_length=320)
    first_name: str = Field(nullable=False, max_length=100)
    last_name: str = Field(nullable=False, max_length=100)
    password_hash: str = Field(nullable=False)
    is_admin: bool = Field(default=False, nullable=False)
    deleted_at: datetime | None = Field(default=None, nullable=True, sa_type=_TZ_COLUMN)
    date_of_birth: date | None = Field(default=None, nullable=True, index=True)
    last_birthday_email_sent_at: date | None = Field(default=None, nullable=True)
    created_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)
    updated_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)


class PasswordResetToken(SQLModel, table=True):
    __tablename__ = "passwordresettoken"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="user.id", nullable=False)
    token_hash: str = Field(index=True, nullable=False)
    expires_at: datetime = Field(nullable=False, sa_type=_TZ_COLUMN)
    used_at: datetime | None = Field(default=None, nullable=True, sa_type=_TZ_COLUMN)
    created_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)


class RefreshToken(SQLModel, table=True):
    __tablename__ = "refreshtoken"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="user.id", index=True, nullable=False)
    token_identifier: str = Field(index=True, unique=True, nullable=False)
    expires_at: datetime = Field(nullable=False, sa_type=_TZ_COLUMN)
    revoked_at: datetime | None = Field(default=None, nullable=True, sa_type=_TZ_COLUMN)
    created_at: datetime = Field(default_factory=_utcnow, nullable=False, sa_type=_TZ_COLUMN)
