"""Tests for US-3 Token Refresh (SCRUM-32).

Traces to stories.md US-3 acceptance criteria and business-rules.md BR-7,
BR-8; PBT-02.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from hypothesis import given, settings as hyp_settings
from jose import jwt as jose_jwt

from app.auth.jwt_utils import create_access_token, decode_access_token
from app.config import get_settings
from tests.strategies import uuids

SIGNUP_PAYLOAD = {
    "email": "refresh-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


def _make_expired_refresh_token() -> str:
    """Hand-crafts a refresh token with an already-past exp, bypassing the
    normal lifetime-based issuance to directly test expiry rejection."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": "00000000-0000-0000-0000-000000000000",
        "iat": now - timedelta(hours=2),
        "exp": now - timedelta(hours=1),
        "jti": "expired-jti",
        "type": "refresh",
    }
    return jose_jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


# --- Integration tests ---------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_rotation_success(client: AsyncClient) -> None:
    """AC1: valid refresh token -> new access token + rotated refresh token."""
    await client.post("/auth/signup", json=SIGNUP_PAYLOAD)
    signin = await client.post(
        "/auth/signin", json={"email": SIGNUP_PAYLOAD["email"], "password": SIGNUP_PAYLOAD["password"]}
    )
    old_refresh = signin.json()["refresh_token"]

    response = await client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"] != old_refresh


@pytest.mark.asyncio
async def test_refresh_expired_token_rejected(client: AsyncClient) -> None:
    """AC2: expired refresh token -> authentication error, no new tokens issued."""
    response = await client.post("/auth/refresh", json={"refresh_token": _make_expired_refresh_token()})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_revoked_reused_token_rejected(client: AsyncClient) -> None:
    """AC3: a refresh token that has already been rotated (revoked) cannot be reused."""
    payload = {**SIGNUP_PAYLOAD, "email": "reuse-test@example.com"}
    await client.post("/auth/signup", json=payload)
    signin = await client.post("/auth/signin", json={"email": payload["email"], "password": payload["password"]})
    original_refresh = signin.json()["refresh_token"]

    first_use = await client.post("/auth/refresh", json={"refresh_token": original_refresh})
    assert first_use.status_code == 200

    second_use = await client.post("/auth/refresh", json={"refresh_token": original_refresh})
    assert second_use.status_code == 401


# --- Property-based test (PBT-02) -------------------------------------------


@given(uuids())
@hyp_settings(max_examples=25, deadline=None)
def test_pbt_jwt_round_trip(user_id) -> None:
    """PBT-02: JWT encode -> decode round-trip returns original claims."""
    token = create_access_token(user_id)
    claims = decode_access_token(token)
    assert claims.sub == user_id
    assert claims.type == "access"
