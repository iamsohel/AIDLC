"""Data access layer for User, PasswordResetToken, RefreshToken.

No business logic here — pure data access (repository pattern per
aidlc-docs/inception/application-design/component-methods.md).
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import PasswordResetToken, RefreshToken, User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, email: str, first_name: str, last_name: str, password_hash: str) -> User:
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            password_hash=password_hash,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.exec(select(User).where(User.email == email))
        return result.first()

    async def get_by_id(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def update_password_hash(self, user_id: UUID, new_hash: str) -> None:
        await self._session.exec(
            update(User).where(User.id == user_id).values(password_hash=new_hash, updated_at=_utcnow())
        )


class PasswordResetTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user_id: UUID, token_hash: str, expires_at: datetime) -> PasswordResetToken:
        token = PasswordResetToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_token_hash(self, token_hash: str) -> PasswordResetToken | None:
        result = await self._session.exec(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        return result.first()

    async def mark_used(self, token_id: UUID) -> None:
        await self._session.exec(
            update(PasswordResetToken).where(PasswordResetToken.id == token_id).values(used_at=_utcnow())
        )


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user_id: UUID, token_identifier: str, expires_at: datetime) -> RefreshToken:
        token = RefreshToken(user_id=user_id, token_identifier=token_identifier, expires_at=expires_at)
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_identifier(self, token_identifier: str) -> RefreshToken | None:
        result = await self._session.exec(
            select(RefreshToken).where(RefreshToken.token_identifier == token_identifier)
        )
        return result.first()

    async def revoke(self, token_identifier: str) -> None:
        await self._session.exec(
            update(RefreshToken)
            .where(RefreshToken.token_identifier == token_identifier)
            .values(revoked_at=_utcnow())
        )

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        await self._session.exec(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_utcnow())
        )
