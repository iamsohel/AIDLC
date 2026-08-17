"""Tests for admin users CRUD (`/admin/users`), add-users-crud-api change.

Traces to specs/user-management/spec.md: Admin user listing/read/update/deactivation.

There is no "promote to admin" endpoint (by design, see design.md Non-Goals),
so tests promote a signed-up user to admin by writing `is_admin` directly via
`db_session`, the same bypass pattern test_reset_password.py uses for
creating reset-token rows directly.
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import EmailAlreadyInUseError, UserAlreadyDeactivatedError, UserNotFoundError
from app.auth.models import User
from app.auth.service import AuthService
from app.users.service import UserService

SIGNUP_PAYLOAD = {
    "email": "admin-test@example.com",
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


async def _signup_admin(client: AsyncClient, db_session: AsyncSession, email: str) -> str:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    signup = await client.post("/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text

    user = await db_session.get(User, UUID(signup.json()["id"]))
    user.is_admin = True
    db_session.add(user)
    await db_session.commit()

    signin = await client.post("/auth/signin", json={"email": email, "password": SIGNUP_PAYLOAD["password"]})
    assert signin.status_code == 200, signin.text
    return signin.json()["access_token"]


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_users_excludes_deactivated(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    active = await auth.signup("list-active@example.com", "A", "B", SIGNUP_PAYLOAD["password"])
    deleted = await auth.signup("list-deleted@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    await service.deactivate_user(deleted.id)

    items, total = await service.list_users(limit=50, offset=0)
    ids = {item.id for item in items}
    assert active.id in ids
    assert deleted.id not in ids
    assert total == len(items)


@pytest.mark.asyncio
async def test_get_user_returns_user(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("get-user-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    fetched = await service.get_user(user.id)
    assert fetched.id == user.id


@pytest.mark.asyncio
async def test_get_user_not_found_raises(db_session: AsyncSession) -> None:
    service = UserService(db_session)
    with pytest.raises(UserNotFoundError):
        await service.get_user(uuid4())


@pytest.mark.asyncio
async def test_update_user_email_conflict_raises(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    await auth.signup("admin-taken@example.com", "A", "B", SIGNUP_PAYLOAD["password"])
    other = await auth.signup("admin-other@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    with pytest.raises(EmailAlreadyInUseError):
        await service.update_user(other.id, None, None, "admin-taken@example.com")


@pytest.mark.asyncio
async def test_deactivate_user_sets_deleted_at(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("admin-deactivate-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])
    user_id = user.id  # captured before expire_all() below invalidates `user`'s loaded attributes

    service = UserService(db_session)
    await service.deactivate_user(user_id)

    # Bulk UPDATE statements don't reliably sync this session's identity map;
    # expire so the re-query below reflects what's actually in the database.
    db_session.expire_all()
    refreshed = (await db_session.exec(select(User).where(User.id == user_id))).one()
    assert refreshed.deleted_at is not None


@pytest.mark.asyncio
async def test_update_user_already_deactivated_raises(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("admin-update-deactivated-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    await service.deactivate_user(user.id)

    with pytest.raises(UserAlreadyDeactivatedError):
        await service.update_user(user.id, "New", None, None)


@pytest.mark.asyncio
async def test_deactivate_user_already_deactivated_raises(db_session: AsyncSession) -> None:
    auth = AuthService(db_session)
    user = await auth.signup("admin-redeactivate-unit@example.com", "A", "B", SIGNUP_PAYLOAD["password"])

    service = UserService(db_session)
    await service.deactivate_user(user.id)

    with pytest.raises(UserAlreadyDeactivatedError):
        await service.deactivate_user(user.id)


# --- Integration tests ----------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_list_users_happy_path(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-list@example.com")
    await _signup_and_signin(client, "admin-list-member@example.com")

    response = await client.get("/admin/users", headers=_auth_headers(admin_token))
    assert response.status_code == 200, response.text
    body = response.json()
    emails = {item["email"] for item in body["items"]}
    assert "admin-list@example.com" in emails
    assert "admin-list-member@example.com" in emails
    assert body["total"] >= 2


@pytest.mark.asyncio
async def test_non_admin_gets_403_on_every_admin_route(client: AsyncClient) -> None:
    token = await _signup_and_signin(client, "non-admin@example.com")
    target_token = await _signup_and_signin(client, "non-admin-target@example.com")
    target_profile = await client.get("/users/me", headers=_auth_headers(target_token))
    target_id = target_profile.json()["id"]

    list_resp = await client.get("/admin/users", headers=_auth_headers(token))
    get_resp = await client.get(f"/admin/users/{target_id}", headers=_auth_headers(token))
    patch_resp = await client.patch(
        f"/admin/users/{target_id}", json={"first_name": "X"}, headers=_auth_headers(token)
    )
    delete_resp = await client.delete(f"/admin/users/{target_id}", headers=_auth_headers(token))

    assert list_resp.status_code == 403
    assert get_resp.status_code == 403
    assert patch_resp.status_code == 403
    assert delete_resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_get_user_not_found_returns_404(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-404@example.com")

    response = await client.get(f"/admin/users/{uuid4()}", headers=_auth_headers(admin_token))
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_admin_update_user_happy_path(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-update@example.com")
    target_token = await _signup_and_signin(client, "admin-update-target@example.com")
    target_profile = await client.get("/users/me", headers=_auth_headers(target_token))
    target_id = target_profile.json()["id"]

    response = await client.patch(
        f"/admin/users/{target_id}", json={"first_name": "Admin-Set"}, headers=_auth_headers(admin_token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["first_name"] == "Admin-Set"


@pytest.mark.asyncio
async def test_admin_deactivate_user_happy_path(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-deactivate@example.com")
    target_token = await _signup_and_signin(client, "admin-deactivate-target@example.com")
    target_profile = await client.get("/users/me", headers=_auth_headers(target_token))
    target_id = target_profile.json()["id"]

    response = await client.delete(f"/admin/users/{target_id}", headers=_auth_headers(admin_token))
    assert response.status_code == 200, response.text

    follow_up = await client.get("/users/me", headers=_auth_headers(target_token))
    assert follow_up.status_code == 401


@pytest.mark.asyncio
async def test_admin_update_already_deactivated_user_returns_409(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-update-409@example.com")
    target_token = await _signup_and_signin(client, "admin-update-409-target@example.com")
    target_profile = await client.get("/users/me", headers=_auth_headers(target_token))
    target_id = target_profile.json()["id"]

    first_delete = await client.delete(f"/admin/users/{target_id}", headers=_auth_headers(admin_token))
    assert first_delete.status_code == 200, first_delete.text

    response = await client.patch(
        f"/admin/users/{target_id}", json={"first_name": "X"}, headers=_auth_headers(admin_token)
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_admin_repeat_deactivate_returns_409(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _signup_admin(client, db_session, "admin-redeactivate-409@example.com")
    target_token = await _signup_and_signin(client, "admin-redeactivate-409-target@example.com")
    target_profile = await client.get("/users/me", headers=_auth_headers(target_token))
    target_id = target_profile.json()["id"]

    first_delete = await client.delete(f"/admin/users/{target_id}", headers=_auth_headers(admin_token))
    assert first_delete.status_code == 200, first_delete.text

    second_delete = await client.delete(f"/admin/users/{target_id}", headers=_auth_headers(admin_token))
    assert second_delete.status_code == 409
