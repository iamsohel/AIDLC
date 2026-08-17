"""UserService — self-service and admin business logic for user profile CRUD.

Mirrors AuthService's pattern: repository calls plus an explicit commit per
business transaction (see app/auth/service.py).
"""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import EmailAlreadyInUseError, UserAlreadyDeactivatedError, UserNotFoundError
from app.auth.models import User
from app.auth.repository import UserRepository
from app.auth.service import normalize_email
from app.db import get_session


class UserService:
    def __init__(self, session: AsyncSession = Depends(get_session)) -> None:
        self._session = session
        self._users = UserRepository(session)

    async def update_own_profile(
        self,
        user: User,
        first_name: str | None,
        last_name: str | None,
        email: str | None,
        date_of_birth: date | None = None,
    ) -> User:
        normalized_email = normalize_email(email) if email is not None else None
        if normalized_email is not None and await self._users.email_taken_by_other(normalized_email, user.id):
            raise EmailAlreadyInUseError(f"Email already registered: {normalized_email}")

        await self._users.update_profile(
            user.id,
            first_name=first_name,
            last_name=last_name,
            email=normalized_email,
            date_of_birth=date_of_birth,
        )
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def deactivate_own_account(self, user: User) -> None:
        await self._users.soft_delete(user.id)
        await self._session.commit()

    async def list_users(self, limit: int, offset: int) -> tuple[list[User], int]:
        items = await self._users.list_active(limit=limit, offset=offset)
        total = await self._users.count_active()
        return items, total

    async def get_user(self, user_id: UUID) -> User:
        """Existence-only lookup. Used by admin read, which must still surface
        deactivated accounts — `deleted_at` is part of the response by design
        (see design.md: the active-only filter can't live in the repository)."""
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(f"No user with id {user_id}")
        return user

    async def _get_active_user(self, user_id: UUID) -> User:
        """Existence + active check, for write operations. A deactivated
        target raises UserAlreadyDeactivatedError (409), distinct from
        UserNotFoundError (404): the id is real, the state just doesn't allow
        this action."""
        user = await self.get_user(user_id)
        if user.deleted_at is not None:
            raise UserAlreadyDeactivatedError(f"User {user_id} is already deactivated")
        return user

    async def update_user(
        self,
        user_id: UUID,
        first_name: str | None,
        last_name: str | None,
        email: str | None,
        date_of_birth: date | None = None,
    ) -> User:
        target = await self._get_active_user(user_id)

        normalized_email = normalize_email(email) if email is not None else None
        if normalized_email is not None and await self._users.email_taken_by_other(normalized_email, target.id):
            raise EmailAlreadyInUseError(f"Email already registered: {normalized_email}")

        await self._users.update_profile(
            target.id,
            first_name=first_name,
            last_name=last_name,
            email=normalized_email,
            date_of_birth=date_of_birth,
        )
        await self._session.commit()
        await self._session.refresh(target)
        return target

    async def deactivate_user(self, user_id: UUID) -> None:
        await self._get_active_user(user_id)
        await self._users.soft_delete(user_id)
        await self._session.commit()
