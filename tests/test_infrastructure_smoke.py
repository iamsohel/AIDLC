"""Sanity check for the test infrastructure itself (SCRUM-23) — not story coverage."""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.repository import UserRepository


@pytest.mark.asyncio
async def test_db_session_roundtrip(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    user = await repo.create(
        email=f"{uuid4()}@example.com",
        first_name="Test",
        last_name="User",
        password_hash="not-a-real-hash",
    )
    await db_session.commit()

    fetched = await repo.get_by_id(user.id)
    assert fetched is not None
    assert fetched.email == user.email


@pytest.mark.asyncio
async def test_client_hits_asgi_app(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    assert response.status_code == 200
