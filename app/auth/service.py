"""AuthService — the sole business-logic orchestrator for the auth feature.

Per Application Design Q2=A: one service handles all 7 endpoints directly,
calling repositories and utility modules (password_utils, jwt_utils) rather
than delegating to sub-services. Methods are added incrementally, one per
story — see aidlc-docs/construction/plans/auth-api-code-generation-plan.md.

Each method commits its own transaction on success (explicit business-
transaction boundary per method), consistent with the atomic multi-row
update required by reset_password (BR-11).
"""

from __future__ import annotations

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import EmailAlreadyRegisteredError, PasswordPolicyError
from app.auth.models import User
from app.auth.password_utils import hash_password
from app.auth.repository import PasswordResetTokenRepository, RefreshTokenRepository, UserRepository
from app.db import get_session

_MIN_PASSWORD_LENGTH = 8


def normalize_email(email: str) -> str:
    """Case-insensitive email normalization (BR-1) — lowercase, trimmed."""
    return email.strip().lower()


def validate_password_policy(password: str) -> None:
    """BR-2: minimum 8 characters, no other complexity requirements."""
    if len(password) < _MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Password must be at least {_MIN_PASSWORD_LENGTH} characters")


class AuthService:
    def __init__(self, session: AsyncSession = Depends(get_session)) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._reset_tokens = PasswordResetTokenRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)

    async def signup(self, email: str, first_name: str, last_name: str, password: str) -> User:
        """Workflow 1 (BR-1, BR-2, BR-3). Per-IP rate limiting (BR-16) is applied
        declaratively at the router layer (slowapi), not here."""
        normalized_email = normalize_email(email)

        existing = await self._users.get_by_email(normalized_email)
        if existing is not None:
            raise EmailAlreadyRegisteredError(f"Email already registered: {normalized_email}")

        validate_password_policy(password)

        password_hash = await hash_password(password)
        user = await self._users.create(
            email=normalized_email,
            first_name=first_name,
            last_name=last_name,
            password_hash=password_hash,
        )
        await self._session.commit()
        return user
