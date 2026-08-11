"""Smoke test for SCRUM-31 — full coverage lands in SCRUM-32."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_refresh_happy_path(client: AsyncClient) -> None:
    await client.post(
        "/auth/signup",
        json={
            "email": "refresh-smoke@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    signin = await client.post(
        "/auth/signin",
        json={"email": "refresh-smoke@example.com", "password": "correcthorsebatterystaple"},
    )
    refresh_token = signin.json()["refresh_token"]

    response = await client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"] != refresh_token


@pytest.mark.asyncio
async def test_refresh_malformed_token_rejected(client: AsyncClient) -> None:
    response = await client.post("/auth/refresh", json={"refresh_token": "not-a-real-jwt"})
    assert response.status_code == 401
