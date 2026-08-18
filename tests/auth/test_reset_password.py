"""Tests for US-5 Reset Password (SCRUM-38).

Traces to stories.md US-5 acceptance criteria and business-rules.md BR-2,
BR-11.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import InvalidCredentialsError, InvalidOrExpiredResetTokenError, PasswordPolicyError
from app.auth.models import PasswordResetToken, RefreshToken
from app.auth.repository import PasswordResetTokenRepository, UserRepository
from app.auth.service import AuthService

SIGNUP_PAYLOAD = {
    "email": "reset-pw-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


async def _create_reset_token(
    session: AsyncSession, user_id, *, expires_at: datetime, used_at: datetime | None = None
) -> str:
    """Manually creates a PasswordResetToken row (bypassing the console-log
    dev-mode path) and returns the raw token value."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    token = await PasswordResetTokenRepository(session).create(
        user_id=user_id, token_hash=token_hash, expires_at=expires_at
    )
    if used_at is not None:
        token.used_at = used_at
        session.add(token)
    await session.commit()
    return raw_token


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_reset_password_success_updates_password_and_revokes_all_sessions(
    db_session: AsyncSession,
) -> None:
    """AC1: valid token + valid password -> password updated, token marked used,
    ALL refresh tokens for the user revoked."""
    service = AuthService(db_session)
    user = await service.signup(SIGNUP_PAYLOAD["email"], "A", "B", SIGNUP_PAYLOAD["password"])
    user_id = user.id  # captured before expire_all() below invalidates `user`'s loaded attributes
    await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")
    await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")  # 2 active sessions

    raw_token = await _create_reset_token(
        db_session, user_id, expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )

    await service.reset_password(raw_token, "newpassword123")

    # Bulk UPDATE statements don't reliably sync this session's identity map
    # (in production each request gets a fresh session, so this only matters
    # for re-reading within a single test); expire so the re-query below
    # reflects what's actually in the database.
    db_session.expire_all()

    token_rows = (
        await db_session.exec(select(PasswordResetToken).where(PasswordResetToken.user_id == user_id))
    ).all()
    assert all(row.used_at is not None for row in token_rows)

    # Asserted here, before the signin calls below — a later successful signin
    # legitimately creates a brand-new (unrevoked) RefreshToken, so checking
    # "all refresh tokens are revoked" only holds for the sessions that
    # existed at reset time, not for sessions created afterward.
    refresh_rows = (await db_session.exec(select(RefreshToken).where(RefreshToken.user_id == user_id))).all()
    assert len(refresh_rows) >= 2
    assert all(row.revoked_at is not None for row in refresh_rows)

    with pytest.raises(InvalidCredentialsError):
        await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")
    await service.signin(SIGNUP_PAYLOAD["email"], "newpassword123", "127.0.0.1")  # must not raise


@pytest.mark.asyncio
async def test_reset_password_expired_token_rejected_password_unchanged(db_session: AsyncSession) -> None:
    """AC2: expired token -> generic error, password not changed."""
    service = AuthService(db_session)
    user = await service.signup(SIGNUP_PAYLOAD["email"], "A", "B", SIGNUP_PAYLOAD["password"])

    raw_token = await _create_reset_token(
        db_session, user.id, expires_at=datetime.now(timezone.utc) - timedelta(hours=1)
    )

    with pytest.raises(InvalidOrExpiredResetTokenError):
        await service.reset_password(raw_token, "newpassword123")

    await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")  # old password still works


@pytest.mark.asyncio
async def test_reset_password_already_used_token_rejected_password_unchanged(db_session: AsyncSession) -> None:
    """AC3: a token already marked used cannot be used again; password unchanged."""
    service = AuthService(db_session)
    user = await service.signup(SIGNUP_PAYLOAD["email"], "A", "B", SIGNUP_PAYLOAD["password"])

    raw_token = await _create_reset_token(
        db_session,
        user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        used_at=datetime.now(timezone.utc),
    )

    with pytest.raises(InvalidOrExpiredResetTokenError):
        await service.reset_password(raw_token, "newpassword123")

    await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")  # old password still works


@pytest.mark.asyncio
async def test_reset_password_short_password_rejected(db_session: AsyncSession) -> None:
    """AC4: new password under 8 chars -> validation error, password not changed."""
    service = AuthService(db_session)
    user = await service.signup(SIGNUP_PAYLOAD["email"], "A", "B", SIGNUP_PAYLOAD["password"])
    raw_token = await _create_reset_token(
        db_session, user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )

    with pytest.raises(PasswordPolicyError):
        await service.reset_password(raw_token, "short")

    await service.signin(SIGNUP_PAYLOAD["email"], SIGNUP_PAYLOAD["password"], "127.0.0.1")  # old password still works


# --- Integration tests ---------------------------------------------------------


@pytest.mark.asyncio
async def test_reset_password_endpoint_happy_path(client: AsyncClient, db_session: AsyncSession) -> None:
    """AC1 via the full request/response cycle."""
    payload = {**SIGNUP_PAYLOAD, "email": "reset-pw-endpoint@example.com"}
    await client.post("/auth/signup", json=payload)

    user = await UserRepository(db_session).get_by_email("reset-pw-endpoint@example.com")
    raw_token = await _create_reset_token(
        db_session, user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )

    response = await client.post(
        "/auth/reset-password", json={"reset_token": raw_token, "new_password": "newpassword123"}
    )
    assert response.status_code == 200, response.text

    signin = await client.post(
        "/auth/signin", json={"email": payload["email"], "password": "newpassword123"}
    )
    assert signin.status_code == 200


@pytest.mark.asyncio
async def test_reset_password_endpoint_expired_token_returns_generic_error(client: AsyncClient) -> None:
    """AC2 via the full request/response cycle: generic error, no internal detail."""
    response = await client.post(
        "/auth/reset-password", json={"reset_token": "not-a-real-token", "new_password": "newpassword123"}
    )
    assert response.status_code == 400
    assert "invalid" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reset_password_endpoint_short_password_returns_validation_error(client: AsyncClient) -> None:
    """AC4 via the full request/response cycle."""
    response = await client.post(
        "/auth/reset-password", json={"reset_token": "irrelevant-token-value", "new_password": "short"}
    )
    assert response.status_code == 422
