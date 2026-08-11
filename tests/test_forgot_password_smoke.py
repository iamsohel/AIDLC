"""Smoke test for SCRUM-34 — full coverage lands in SCRUM-35."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_forgot_password_known_and_unknown_email_identical(client: AsyncClient) -> None:
    await client.post(
        "/auth/signup",
        json={
            "email": "forgot-smoke@example.com",
            "first_name": "A",
            "last_name": "B",
            "password": "correcthorsebatterystaple",
        },
    )
    known = await client.post("/auth/forgot-password", json={"email": "forgot-smoke@example.com"})
    unknown = await client.post("/auth/forgot-password", json={"email": "no-such-user@example.com"})

    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
