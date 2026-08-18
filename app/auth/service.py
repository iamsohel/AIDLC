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

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.audit.models import LoginAuditEventType
from app.audit.service import AuditLogService
from app.auth.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    InvalidOrExpiredResetTokenError,
    InvalidOrExpiredTokenError,
    PasswordPolicyError,
)
from app.auth.jwt_utils import create_access_token, create_refresh_token, decode_refresh_token
from app.auth.models import User
from app.auth.password_utils import hash_password, verify_password
from app.auth.repository import PasswordResetTokenRepository, RefreshTokenRepository, UserRepository
from app.config import get_settings
from app.db import get_session

logger = logging.getLogger(__name__)

_MIN_PASSWORD_LENGTH = 8
_RESET_TOKEN_LIFETIME_HOURS = 24  # FR-4

# Fixed, valid bcrypt hash used as a decoy verify target when the submitted
# email doesn't match any account, so an unknown-email signin still performs
# a bcrypt comparison (BR-4: caller cannot distinguish the two cases).
_DUMMY_PASSWORD_HASH = "$2b$12$CwTycUXWue0Thq9StjUM0uJ8i4v.q6c0RY0GwCLz7XFA0gGqHqNQe"


def normalize_email(email: str) -> str:
    """Case-insensitive email normalization (BR-1) — lowercase, trimmed."""
    return email.strip().lower()


def _ensure_aware_utc(dt: datetime) -> datetime:
    """asyncpg/SQLAlchemy can return naive datetimes for timestamptz columns
    depending on driver settings, even though every value this app writes is
    UTC-aware (_utcnow() in models.py). Normalize before comparing against an
    in-memory aware datetime.now(timezone.utc) to avoid TypeError."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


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
        self._audit = AuditLogService(session)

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

    async def signin(self, email: str, password: str, ip_address: str) -> tuple[str, str]:
        """Workflow 2 (BR-4). Per-IP/per-account rate limiting (BR-14) is applied
        at the router layer (per-IP via slowapi) and by the caller checking the
        per-account AccountRateLimiter before invoking this method.

        Every attempt records exactly one audit event (FR-15). `user_id` is
        populated whenever the email matched a real account — even on a
        failure (wrong password, deactivated account) — and left `None` only
        when no account matches the submitted email at all (BR-26). This is
        never surfaced in the HTTP response itself (BR-4 unchanged)."""
        normalized_email = normalize_email(email)
        user = await self._users.get_by_email(normalized_email)

        if user is None:
            await verify_password(password, _DUMMY_PASSWORD_HASH)
            await self._audit.record(LoginAuditEventType.SIGNIN_FAILURE, normalized_email, None, ip_address)
            raise InvalidCredentialsError("Invalid email or password")

        if not await verify_password(password, user.password_hash):
            await self._audit.record(LoginAuditEventType.SIGNIN_FAILURE, normalized_email, user.id, ip_address)
            raise InvalidCredentialsError("Invalid email or password")

        if user.deleted_at is not None:
            await self._audit.record(LoginAuditEventType.SIGNIN_FAILURE, normalized_email, user.id, ip_address)
            raise InvalidCredentialsError("Invalid email or password")

        access_token = create_access_token(user.id)
        refresh_token, jti = create_refresh_token(user.id)

        settings = get_settings()
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.refresh_token_lifetime_seconds)
        await self._refresh_tokens.create(user_id=user.id, token_identifier=jti, expires_at=expires_at)
        await self._session.commit()

        await self._audit.record(LoginAuditEventType.SIGNIN_SUCCESS, normalized_email, user.id, ip_address)

        return access_token, refresh_token

    async def refresh_tokens(self, refresh_token: str) -> tuple[str, str]:
        """Workflow 3 (BR-7, BR-8): validate + rotate a refresh token."""
        claims = decode_refresh_token(refresh_token)  # raises InvalidOrExpiredTokenError on bad sig/expiry/type

        existing = await self._refresh_tokens.get_by_identifier(claims.jti)
        now = datetime.now(timezone.utc)
        if (
            existing is None
            or existing.revoked_at is not None
            or _ensure_aware_utc(existing.expires_at) <= now
        ):
            raise InvalidOrExpiredTokenError("Refresh token is invalid, expired, or revoked")

        user = await self._users.get_by_id(claims.sub)
        if user is None or user.deleted_at is not None:
            raise InvalidOrExpiredTokenError("Refresh token is invalid, expired, or revoked")

        await self._refresh_tokens.revoke(claims.jti)

        new_access_token = create_access_token(claims.sub)
        new_refresh_token, new_jti = create_refresh_token(claims.sub)

        settings = get_settings()
        new_expires_at = now + timedelta(seconds=settings.refresh_token_lifetime_seconds)
        await self._refresh_tokens.create(user_id=claims.sub, token_identifier=new_jti, expires_at=new_expires_at)
        await self._session.commit()

        return new_access_token, new_refresh_token

    async def request_password_reset(self, email: str) -> None:
        """Workflow 4 (BR-9, BR-10). Per-IP/per-account rate limiting (BR-14) is
        applied at the router layer, same pattern as signin. Always returns None
        regardless of whether the email matched an account (BR-9: caller cannot
        distinguish the two cases via this method's behavior)."""
        normalized_email = normalize_email(email)
        user = await self._users.get_by_email(normalized_email)

        if user is not None:
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            expires_at = datetime.now(timezone.utc) + timedelta(hours=_RESET_TOKEN_LIFETIME_HOURS)
            await self._reset_tokens.create(user_id=user.id, token_hash=token_hash, expires_at=expires_at)
            await self._session.commit()

            settings = get_settings()
            if settings.dev_mode:
                # DEV-MODE ONLY (FR-4): logs the raw reset token instead of emailing it.
                # MUST NOT be reachable when dev_mode is False (SECURITY-03 exception, explicitly flagged).
                logger.info("DEV-MODE password reset token for %s: %s", user.id, raw_token)

    async def reset_password(self, reset_token: str, new_password: str) -> None:
        """Workflow 5 (BR-11). Validates the reset token and new password, then
        performs the update/mark-used/revoke-all as a single business
        transaction (one commit at the end) so a failure partway through
        cannot leave inconsistent state (nfr-requirements.md Reliability)."""
        token_hash = hashlib.sha256(reset_token.encode()).hexdigest()
        token = await self._reset_tokens.get_by_token_hash(token_hash)

        now = datetime.now(timezone.utc)
        if token is None or token.used_at is not None or _ensure_aware_utc(token.expires_at) <= now:
            raise InvalidOrExpiredResetTokenError("Reset token is invalid, expired, or already used")

        validate_password_policy(new_password)

        new_hash = await hash_password(new_password)
        await self._users.update_password_hash(token.user_id, new_hash)
        await self._reset_tokens.mark_used(token.id)
        await self._refresh_tokens.revoke_all_for_user(token.user_id)
        await self._session.commit()
