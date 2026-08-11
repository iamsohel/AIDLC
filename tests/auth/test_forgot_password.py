"""Tests for US-4 Forgot Password (SCRUM-35).

Traces to stories.md US-4 acceptance criteria and business-rules.md BR-9,
BR-10, BR-14.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import PasswordResetToken
from app.auth.service import AuthService

SIGNUP_PAYLOAD = {
    "email": "forgot-pw-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_request_password_reset_known_email_creates_token(db_session: AsyncSession) -> None:
    """AC1: reset token generated with 24h expiry for a registered email."""
    service = AuthService(db_session)
    user = await service.signup(SIGNUP_PAYLOAD["email"], "A", "B", SIGNUP_PAYLOAD["password"])

    before = datetime.now(timezone.utc)
    await service.request_password_reset(SIGNUP_PAYLOAD["email"])

    rows = (
        await db_session.exec(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    ).all()
    assert len(rows) == 1
    token = rows[0]
    assert token.used_at is None
    expected_expiry = before + timedelta(hours=24)
    assert abs((token.expires_at.replace(tzinfo=timezone.utc) - expected_expiry).total_seconds()) < 60


@pytest.mark.asyncio
async def test_request_password_reset_unknown_email_creates_no_token(db_session: AsyncSession) -> None:
    """AC2 (data side): no token row created for an unregistered email."""
    service = AuthService(db_session)
    await service.request_password_reset("nobody-here@example.com")

    rows = (await db_session.exec(select(PasswordResetToken))).all()
    assert len(rows) == 0


# --- Integration tests ---------------------------------------------------------


@pytest.mark.asyncio
async def test_forgot_password_registered_and_unregistered_identical_response(
    client: AsyncClient,
) -> None:
    """AC1 + AC2: identical response for registered vs unregistered email (no enumeration)."""
    await client.post("/auth/signup", json=SIGNUP_PAYLOAD)

    registered = await client.post("/auth/forgot-password", json={"email": SIGNUP_PAYLOAD["email"]})
    unregistered = await client.post(
        "/auth/forgot-password", json={"email": "definitely-not-registered@example.com"}
    )

    assert registered.status_code == unregistered.status_code == 200
    assert registered.json() == unregistered.json()


@pytest.mark.asyncio
async def test_forgot_password_rate_limit_per_account(client: AsyncClient) -> None:
    """AC3: repeated forgot-password requests are throttled once the per-account limit is exceeded."""
    email = "forgot-pw-rate-limited@example.com"
    for i in range(5):
        response = await client.post("/auth/forgot-password", json={"email": email})
        assert response.status_code == 200, f"attempt {i} unexpected status: {response.text}"

    sixth = await client.post("/auth/forgot-password", json={"email": email})
    assert sixth.status_code == 429
