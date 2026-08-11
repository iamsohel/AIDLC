"""Smoke test for SCRUM-25 — full coverage lands in SCRUM-26."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signup_happy_path(client: AsyncClient) -> None:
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
    assert body["email"] == "new.user@example.com"
    assert "password" not in body
    assert "password_hash" not in body


@pytest.mark.asyncio
async def test_signup_duplicate_email(client: AsyncClient) -> None:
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


@pytest.mark.asyncio
async def test_signup_short_password(client: AsyncClient) -> None:
    response = await client.post(
        "/auth/signup",
        json={"email": "short@example.com", "first_name": "A", "last_name": "B", "password": "short"},
    )
    assert response.status_code == 422
