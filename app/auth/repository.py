"""Data access layer for User, PasswordResetToken, RefreshToken.

No business logic here — pure data access (repository pattern per
aidlc-docs/inception/application-design/component-methods.md).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy import extract, or_
from sqlmodel import func, select, update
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

    async def list_active(self, limit: int, offset: int) -> list[User]:
        result = await self._session.exec(
            select(User).where(User.deleted_at.is_(None)).order_by(User.created_at).offset(offset).limit(limit)
        )
        return list(result.all())

    async def count_active(self) -> int:
        result = await self._session.exec(select(func.count()).select_from(User).where(User.deleted_at.is_(None)))
        return result.one()

    async def email_taken_by_other(self, email: str, exclude_user_id: UUID) -> bool:
        result = await self._session.exec(
            select(User).where(User.email == email, User.id != exclude_user_id)
        )
        return result.first() is not None

    async def update_profile(
        self,
        user_id: UUID,
        first_name: str | None = None,
        last_name: str | None = None,
        email: str | None = None,
        date_of_birth: date | None = None,
    ) -> None:
        values: dict[str, object] = {"updated_at": _utcnow()}
        if first_name is not None:
            values["first_name"] = first_name
        if last_name is not None:
            values["last_name"] = last_name
        if email is not None:
            values["email"] = email
        if date_of_birth is not None:
            values["date_of_birth"] = date_of_birth
        await self._session.exec(update(User).where(User.id == user_id).values(**values))

    async def soft_delete(self, user_id: UUID) -> None:
        await self._session.exec(
            update(User).where(User.id == user_id).values(deleted_at=_utcnow(), updated_at=_utcnow())
        )

    async def get_birthday_matches(self, month: int, day: int, today: date) -> list[User]:
        """Active users whose date_of_birth month/day matches, excluding users
        already emailed for this calendar year's birthday (BR-18, BR-19, BR-20).

        Plain month/day equality also implements BR-18's leap-day rule for free:
        a Feb-29 user's day (29) only equals `day` when `today` is itself Feb 29
        (any other February date has day <= 28), so no separate leap-year branch
        is needed here.
        """
        not_sent_this_year = or_(
            User.last_birthday_email_sent_at.is_(None),
            extract("year", User.last_birthday_email_sent_at) != today.year,
        )
        result = await self._session.exec(
            select(User).where(
                extract("month", User.date_of_birth) == month,
                extract("day", User.date_of_birth) == day,
                User.deleted_at.is_(None),
                not_sent_this_year,
            )
        )
        return list(result.all())

    async def mark_birthday_email_sent(self, user_id: UUID, sent_at: date) -> None:
        await self._session.exec(
            update(User).where(User.id == user_id).values(last_birthday_email_sent_at=sent_at)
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
