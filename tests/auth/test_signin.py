"""Tests for US-2 Signin (SCRUM-29).

Traces to stories.md US-2 acceptance criteria and business-rules.md BR-4, BR-14.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import InvalidCredentialsError
from app.auth.service import AuthService

SIGNUP_PAYLOAD = {
    "email": "signin-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


async def _signup(client: AsyncClient, email: str = SIGNUP_PAYLOAD["email"]) -> None:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    response = await client.post("/auth/signup", json=payload)
    assert response.status_code == 201, response.text


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_signin_service_wrong_password_raises_generic_error(db_session: AsyncSession) -> None:
    """BR-4."""
    service = AuthService(db_session)
    await service.signup("unit-signin@example.com", "A", "B", "correcthorsebatterystaple")

    with pytest.raises(InvalidCredentialsError):
        await service.signin("unit-signin@example.com", "wrongpassword")


@pytest.mark.asyncio
async def test_signin_service_unknown_email_raises_same_error_type(db_session: AsyncSession) -> None:
    """BR-4."""
    service = AuthService(db_session)
    with pytest.raises(InvalidCredentialsError):
        await service.signin("does-not-exist@example.com", "whatever123")


# --- Integration tests ---------------------------------------------------------


@pytest.mark.asyncio
async def test_signin_happy_path_returns_token_pair(client: AsyncClient) -> None:
    """AC1."""
    await _signup(client)
    response = await client.post(
        "/auth/signin", json={"email": SIGNUP_PAYLOAD["email"], "password": SIGNUP_PAYLOAD["password"]}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]


@pytest.mark.asyncio
async def test_signin_wrong_password_and_unknown_email_return_identical_response(
    client: AsyncClient,
) -> None:
    """AC2: caller cannot distinguish 'email not found' from 'wrong password'."""
    await _signup(client, email="identical-error@example.com")

    wrong_password_response = await client.post(
        "/auth/signin", json={"email": "identical-error@example.com", "password": "wrongpassword"}
    )
    unknown_email_response = await client.post(
        "/auth/signin", json={"email": "totally-unregistered@example.com", "password": "wrongpassword"}
    )

    assert wrong_password_response.status_code == unknown_email_response.status_code == 401
    assert wrong_password_response.json() == unknown_email_response.json()


@pytest.mark.asyncio
async def test_signin_rate_limit_per_account(client: AsyncClient) -> None:
    """AC3: repeated failed signin attempts are throttled once the per-account limit is exceeded."""
    await _signup(client, email="rate-limited-signin@example.com")

    for i in range(5):
        response = await client.post(
            "/auth/signin",
            json={"email": "rate-limited-signin@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401, f"attempt {i} unexpected status: {response.text}"

    sixth = await client.post(
        "/auth/signin", json={"email": "rate-limited-signin@example.com", "password": "wrongpassword"}
    )
    assert sixth.status_code == 429
