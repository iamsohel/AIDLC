"""Tests for US-1 Signup (SCRUM-26).

Traces to stories.md US-1 acceptance criteria and business-rules.md BR-1,
BR-2, BR-3, BR-16.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from hypothesis import given, settings
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import EmailAlreadyRegisteredError, PasswordPolicyError
from app.auth.password_utils import hash_password, verify_password
from app.auth.service import AuthService, normalize_email, validate_password_policy
from tests.strategies import valid_passwords

# --- Unit tests -------------------------------------------------------------


def test_normalize_email_lowercases_and_trims() -> None:
    """BR-1."""
    assert normalize_email("  User@Example.COM  ") == "user@example.com"


def test_validate_password_policy_rejects_short_password() -> None:
    """BR-2."""
    with pytest.raises(PasswordPolicyError):
        validate_password_policy("short1")


def test_validate_password_policy_accepts_min_length() -> None:
    """BR-2."""
    validate_password_policy("12345678")  # exactly 8 chars, must not raise


@pytest.mark.asyncio
async def test_signup_hashes_password_not_stored_plaintext(db_session: AsyncSession) -> None:
    """BR-3."""
    service = AuthService(db_session)
    user = await service.signup("hash-test@example.com", "A", "B", "correcthorsebatterystaple")
    assert user.password_hash != "correcthorsebatterystaple"
    assert await verify_password("correcthorsebatterystaple", user.password_hash)


# --- Integration tests (full request/response cycle) ------------------------


@pytest.mark.asyncio
async def test_signup_happy_path_returns_public_profile(client: AsyncClient) -> None:
    """AC1: valid signup creates account immediately, returns public profile without password data."""
    response = await client.post(
        "/auth/signup",
        json={
            "email": "New.User@Example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password": "correcthorsebatterystaple",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "new.user@example.com"  # BR-1 normalization visible in response
    assert body["first_name"] == "Ada"
    assert body["last_name"] == "Lovelace"
    assert "id" in body
    assert "password" not in body
    assert "password_hash" not in body


@pytest.mark.asyncio
async def test_signup_duplicate_email_returns_clear_error(client: AsyncClient) -> None:
    """AC2: registering an already-used email returns a clear, specific error."""
    payload = {
        "email": "dup@example.com",
        "first_name": "A",
        "last_name": "B",
        "password": "correcthorsebatterystaple",
    }
    first = await client.post("/auth/signup", json=payload)
    assert first.status_code == 201

    second = await client.post("/auth/signup", json=payload)
    assert second.status_code == 409
    assert "already registered" in second.json()["detail"].lower()


@pytest.mark.asyncio
async def test_signup_short_password_rejected_no_account_created(client: AsyncClient) -> None:
    """AC3: password under 8 chars -> validation error, no account created."""
    response = await client.post(
        "/auth/signup",
        json={"email": "short-pw@example.com", "first_name": "A", "last_name": "B", "password": "short"},
    )
    assert response.status_code == 422

    # Confirm no account was actually created (can now sign up successfully with a valid password)
    retry = await client.post(
        "/auth/signup",
        json={
            "email": "short-pw@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    assert retry.status_code == 201


@pytest.mark.asyncio
async def test_signup_malformed_email_rejected(client: AsyncClient) -> None:
    """AC4: malformed email -> validation error, no account created."""
    response = await client.post(
        "/auth/signup",
        json={
            "email": "not-an-email",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_signup_password_hash_never_in_response(client: AsyncClient) -> None:
    """AC5 (response side): password/hash never appears anywhere in the response body."""
    response = await client.post(
        "/auth/signup",
        json={
            "email": "no-leak@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    assert response.status_code == 201
    assert "correcthorsebatterystaple" not in response.text


@pytest.mark.asyncio
async def test_signup_rate_limit_per_ip(client: AsyncClient) -> None:
    """BR-16: signup limited to 5 requests/hour per IP; 6th request in the window is throttled."""
    for i in range(5):
        response = await client.post(
            "/auth/signup",
            json={
                "email": f"rate-limit-{i}@example.com",
                "first_name": "A",
                "last_name": "B",
                "password": "correcthorsebatterystaple",
            },
        )
        assert response.status_code == 201, f"request {i} failed: {response.text}"

    sixth = await client.post(
        "/auth/signup",
        json={
            "email": "rate-limit-6@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    assert sixth.status_code == 429


# --- Property-based test (PBT-03) -------------------------------------------


@given(valid_passwords())
@settings(max_examples=15, deadline=None)
def test_pbt_password_hash_invariant(password: str) -> None:
    """PBT-03: hashing never returns plaintext; verify is consistent for any valid password.

    The "wrong password" case flips the first character rather than appending
    a suffix: bcrypt truncates its input at 72 bytes, so appending to an
    already-72-byte password wouldn't change what bcrypt actually hashes,
    making the two "different" passwords verify as equal for reasons that
    have nothing to do with our hashing logic. Flipping the first character
    guarantees a real difference within the truncation boundary.
    """
    import asyncio

    async def _check() -> None:
        hashed = await hash_password(password)
        assert hashed != password
        assert await verify_password(password, hashed)

        wrong_char = "!" if password[0] != "!" else "?"
        wrong_password = wrong_char + password[1:]
        assert not await verify_password(wrong_password, hashed)

    asyncio.run(_check())
