"""Smoke test for SCRUM-28 — full coverage lands in SCRUM-29."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signin_happy_path(client: AsyncClient) -> None:
    await client.post(
        "/auth/signup",
        json={
            "email": "signin-smoke@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    response = await client.post(
        "/auth/signin",
        json={"email": "signin-smoke@example.com", "password": "correcthorsebatterystaple"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body


@pytest.mark.asyncio
async def test_signin_wrong_password_generic_error(client: AsyncClient) -> None:
    response = await client.post(
        "/auth/signin", json={"email": "nonexistent@example.com", "password": "whatever123"}
    )
    assert response.status_code == 401
