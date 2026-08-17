"""Tests for self-service users CRUD (`/users/me`), add-users-crud-api change.

Traces to specs/user-management/spec.md: Self-service profile read/update/deactivation.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from sqlmodel import select

from app.auth.exceptions import EmailAlreadyInUseError
from app.auth.models import User
from app.auth.service import AuthService
from app.users.service import UserService

SIGNUP_PAYLOAD = {
    "email": "self-service-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _signup_and_signin(client: AsyncClient, email: str) -> str:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    signup = await client.post("/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text
    signin = await client.post("/auth/signin", json={"email": email, "password": SIGNUP_PAYLOAD["password"]})
    assert signin.status_code == 200, signin.text
    return signin.json()["access_token"]


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_own_profile_updates_name_fields(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("update-name-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    updated = await service.update_own_profile(user, "New", "Name", None)

    assert updated.first_name == "New"
    assert updated.last_name == "Name"


@pytest.mark.asyncio
async def test_update_own_profile_change_email_success(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("change-email-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    updated = await service.update_own_profile(user, None, None, "changed-email-unit@example.com")

    assert updated.email == "changed-email-unit@example.com"


@pytest.mark.asyncio
async def test_update_own_profile_email_conflict_raises(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    await auth.signup("taken-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])
    other = await auth.signup("other-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    with pytest.raises(EmailAlreadyInUseError):
        await service.update_own_profile(other, None, None, "taken-unit@example.com")


@pytest.mark.asyncio
async def test_deactivate_own_account_sets_deleted_at(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("deactivate-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])
    user_id = user.id  # captured before expire_all() below invalidates `user`'s loaded attributes

    service = UserService(db_session)
    await service.deactivate_own_account(user)

    # Bulk UPDATE statements don't reliably sync this session's identity map;
    # expire so the re-query below reflects what's actually in the database.
    db_session.expire_all()
    refreshed = (await db_session.exec(select(User).where(User.id == user_id))).one()
    assert refreshed.deleted_at is not None


# --- Integration tests ----------------------------------------------------------


@pytest.mark.asyncio
async def test_get_my_profile_happy_path(client: AsyncClient) -> None:
    token = await _signup_and_signin(client, "get-me@example.com")
    response = await client.get("/users/me", headers=_auth_headers(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["email"] == "get-me@example.com"
    assert "password_hash" not in body


@pytest.mark.asyncio
async def test_get_my_profile_unauthenticated_returns_401(client: AsyncClient) -> None:
    response = await client.get("/users/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_my_profile_happy_path(client: AsyncClient) -> None:
    token = await _signup_and_signin(client, "update-me@example.com")
    response = await client.patch("/users/me", json={"first_name": "Updated"}, headers=_auth_headers(token))
    assert response.status_code == 200, response.text
    assert response.json()["first_name"] == "Updated"


@pytest.mark.asyncio
async def test_update_my_profile_email_conflict_returns_409(client: AsyncClient) -> None:
    await _signup_and_signin(client, "conflict-owner@example.com")
    token = await _signup_and_signin(client, "conflict-requester@example.com")

    response = await client.patch(
        "/users/me", json={"email": "conflict-owner@example.com"}, headers=_auth_headers(token)
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_delete_my_account_deactivates_and_confirms(client: AsyncClient) -> None:
    token = await _signup_and_signin(client, "delete-me@example.com")
    response = await client.delete("/users/me", headers=_auth_headers(token))
    assert response.status_code == 200, response.text

    follow_up = await client.get("/users/me", headers=_auth_headers(token))
    assert follow_up.status_code == 401


@pytest.mark.asyncio
async def test_update_my_profile_valid_date_of_birth_is_saved_and_echoed(client: AsyncClient) -> None:
    """FR-10."""
    token = await _signup_and_signin(client, "dob-valid@example.com")
    response = await client.patch(
        "/users/me", json={"date_of_birth": "1990-08-17"}, headers=_auth_headers(token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["date_of_birth"] == "1990-08-17"

    follow_up = await client.get("/users/me", headers=_auth_headers(token))
    assert follow_up.json()["date_of_birth"] == "1990-08-17"


@pytest.mark.asyncio
async def test_update_my_profile_future_date_of_birth_rejected(client: AsyncClient) -> None:
    """BR-17."""
    token = await _signup_and_signin(client, "dob-future@example.com")
    response = await client.patch(
        "/users/me", json={"date_of_birth": "2999-01-01"}, headers=_auth_headers(token)
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_my_profile_date_of_birth_over_120_years_ago_rejected(client: AsyncClient) -> None:
    """BR-17."""
    token = await _signup_and_signin(client, "dob-too-old@example.com")
    response = await client.patch(
        "/users/me", json={"date_of_birth": "1850-01-01"}, headers=_auth_headers(token)
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_my_profile_date_of_birth_defaults_to_null(client: AsyncClient) -> None:
    token = await _signup_and_signin(client, "dob-unset@example.com")
    response = await client.get("/users/me", headers=_auth_headers(token))
    assert response.json()["date_of_birth"] is None


@pytest.mark.asyncio
async def test_updating_own_profile_does_not_affect_other_users(client: AsyncClient) -> None:
    token_a = await _signup_and_signin(client, "isolation-a@example.com")
    await _signup_and_signin(client, "isolation-b@example.com")

    await client.patch("/users/me", json={"first_name": "Changed"}, headers=_auth_headers(token_a))

    b_login = await client.post(
        "/auth/signin", json={"email": "isolation-b@example.com", "password": SIGNUP_PAYLOAD["password"]}
    )
    token_b = b_login.json()["access_token"]
    b_profile = await client.get("/users/me", headers=_auth_headers(token_b))
    assert b_profile.json()["first_name"] == SIGNUP_PAYLOAD["first_name"]
