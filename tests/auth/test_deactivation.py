"""Tests for deactivated-account authentication rejection, add-users-crud-api change.

Traces to specs/user-management/spec.md: "Deactivated accounts cannot authenticate".
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User

SIGNUP_PAYLOAD = {
    "email": "deactivation-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


async def _signup_signin_and_deactivate(
    client: AsyncClient, db_session: AsyncSession, email: str
) -> tuple[str, str]:
    """Signs up and signs in, then deactivates the account. Returns the
    (access_token, refresh_token) pair issued BEFORE deactivation, so tests
    can confirm a pre-existing token is rejected afterward."""
    payload = {**SIGNUP_PAYLOAD, "email": email}
    signup = await client.post("/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text

    signin = await client.post("/auth/signin", json={"email": email, "password": SIGNUP_PAYLOAD["password"]})
    assert signin.status_code == 200, signin.text
    tokens = signin.json()

    user = await db_session.get(User, UUID(signup.json()["id"]))
    user.deleted_at = datetime.now(timezone.utc)
    db_session.add(user)
    await db_session.commit()

    return tokens["access_token"], tokens["refresh_token"]


@pytest.mark.asyncio
async def test_deactivated_user_cannot_signin(client: AsyncClient, db_session: AsyncSession) -> None:
    await _signup_signin_and_deactivate(client, db_session, "deactivated-signin@example.com")

    response = await client.post(
        "/auth/signin",
        json={"email": "deactivated-signin@example.com", "password": SIGNUP_PAYLOAD["password"]},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_deactivated_user_refresh_token_rejected(client: AsyncClient, db_session: AsyncSession) -> None:
    _, refresh_token = await _signup_signin_and_deactivate(client, db_session, "deactivated-refresh@example.com")

    response = await client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_deactivated_user_cannot_use_pre_deactivation_access_token(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    access_token, _ = await _signup_signin_and_deactivate(client, db_session, "deactivated-me@example.com")

    response = await client.get("/users/me", headers={"Authorization": f"Bearer {access_token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_repeat_delete_me_after_deactivation_returns_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    access_token, _ = await _signup_signin_and_deactivate(
        client, db_session, "deactivated-repeat-delete@example.com"
    )

    response = await client.delete("/users/me", headers={"Authorization": f"Bearer {access_token}"})
    assert response.status_code == 401
