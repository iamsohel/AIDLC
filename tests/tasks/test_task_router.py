"""Tests for /tasks endpoints (SCRUM-76/79): happy path, validation, not-found,
authorization, pagination, unauthenticated access.
"""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User

SIGNUP_PAYLOAD = {
    "email": "task-router-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _signup_and_signin(client: AsyncClient, email: str) -> tuple[str, str]:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    signup = await client.post("/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text
    user_id = signup.json()["id"]
    signin = await client.post("/auth/signin", json={"email": email, "password": SIGNUP_PAYLOAD["password"]})
    assert signin.status_code == 200, signin.text
    return signin.json()["access_token"], user_id


async def _signup_admin(client: AsyncClient, db_session: AsyncSession, email: str) -> tuple[str, str]:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    signup = await client.post("/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text
    user_id = signup.json()["id"]

    user = await db_session.get(User, UUID(user_id))
    user.is_admin = True
    db_session.add(user)
    await db_session.commit()

    signin = await client.post("/auth/signin", json={"email": email, "password": SIGNUP_PAYLOAD["password"]})
    assert signin.status_code == 200, signin.text
    return signin.json()["access_token"], user_id


def _task_payload(assignee_id: str) -> dict:
    return {
        "name": "Write the report",
        "description": "Quarterly report",
        "status": "TODO",
        "start_date": "2026-01-01",
        "end_date": "2026-01-10",
        "assignee_id": assignee_id,
    }


@pytest.mark.asyncio
async def test_create_task_happy_path(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-create@example.com")

    response = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "Write the report"
    assert body["status"] == "TODO"
    assert body["assignee_id"] == user_id


@pytest.mark.asyncio
async def test_create_task_end_date_before_start_date_returns_422(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-bad-dates@example.com")
    payload = _task_payload(user_id)
    payload["start_date"] = "2026-01-10"
    payload["end_date"] = "2026-01-01"

    response = await client.post("/tasks", json=payload, headers=_auth_headers(token))

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_create_task_unknown_assignee_returns_422(client: AsyncClient) -> None:
    token, _ = await _signup_and_signin(client, "task-bad-assignee@example.com")
    payload = _task_payload(str(uuid4()))

    response = await client.post("/tasks", json=payload, headers=_auth_headers(token))

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_create_task_whitespace_only_name_returns_422(client: AsyncClient) -> None:
    """BR-29: name must be non-empty after trimming."""
    token, user_id = await _signup_and_signin(client, "task-blank-name@example.com")
    payload = _task_payload(user_id)
    payload["name"] = "   "

    response = await client.post("/tasks", json=payload, headers=_auth_headers(token))

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_create_task_invalid_status_returns_422(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-bad-status@example.com")
    payload = _task_payload(user_id)
    payload["status"] = "NOT_A_REAL_STATUS"

    response = await client.post("/tasks", json=payload, headers=_auth_headers(token))

    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_list_tasks_pagination(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-list@example.com")
    for _ in range(3):
        create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
        assert create.status_code == 201, create.text

    response = await client.get("/tasks", params={"limit": 2, "offset": 0}, headers=_auth_headers(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["items"]) == 2
    assert body["limit"] == 2


@pytest.mark.asyncio
async def test_get_task_not_found_returns_404(client: AsyncClient) -> None:
    token, _ = await _signup_and_signin(client, "task-get-404@example.com")

    response = await client.get(f"/tasks/{uuid4()}", headers=_auth_headers(token))

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_task_by_assignee_succeeds(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-update-assignee@example.com")
    create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
    task_id = create.json()["id"]

    response = await client.patch(
        f"/tasks/{task_id}", json={"status": "DONE"}, headers=_auth_headers(token)
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "DONE"


@pytest.mark.asyncio
async def test_update_task_by_admin_succeeds(client: AsyncClient, db_session: AsyncSession) -> None:
    token, user_id = await _signup_and_signin(client, "task-update-owner@example.com")
    admin_token, _ = await _signup_admin(client, db_session, "task-update-admin@example.com")
    create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
    task_id = create.json()["id"]

    response = await client.patch(
        f"/tasks/{task_id}", json={"status": "DONE"}, headers=_auth_headers(admin_token)
    )

    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_update_task_by_neither_assignee_nor_admin_returns_403(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-update-owner2@example.com")
    other_token, _ = await _signup_and_signin(client, "task-update-other@example.com")
    create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
    task_id = create.json()["id"]

    response = await client.patch(
        f"/tasks/{task_id}", json={"status": "DONE"}, headers=_auth_headers(other_token)
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_nonexistent_task_returns_404(client: AsyncClient) -> None:
    token, _ = await _signup_and_signin(client, "task-update-404@example.com")

    response = await client.patch(
        f"/tasks/{uuid4()}", json={"status": "DONE"}, headers=_auth_headers(token)
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_task_by_assignee_succeeds(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-delete-assignee@example.com")
    create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
    task_id = create.json()["id"]

    response = await client.delete(f"/tasks/{task_id}", headers=_auth_headers(token))

    assert response.status_code == 200, response.text
    follow_up = await client.get(f"/tasks/{task_id}", headers=_auth_headers(token))
    assert follow_up.status_code == 404


@pytest.mark.asyncio
async def test_delete_task_by_neither_assignee_nor_admin_returns_403(client: AsyncClient) -> None:
    token, user_id = await _signup_and_signin(client, "task-delete-owner@example.com")
    other_token, _ = await _signup_and_signin(client, "task-delete-other@example.com")
    create = await client.post("/tasks", json=_task_payload(user_id), headers=_auth_headers(token))
    task_id = create.json()["id"]

    response = await client.delete(f"/tasks/{task_id}", headers=_auth_headers(other_token))

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_nonexistent_task_returns_404(client: AsyncClient) -> None:
    token, _ = await _signup_and_signin(client, "task-delete-404@example.com")

    response = await client.delete(f"/tasks/{uuid4()}", headers=_auth_headers(token))

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_all_task_routes_reject_unauthenticated(client: AsyncClient) -> None:
    task_id = uuid4()

    create = await client.post("/tasks", json=_task_payload(str(task_id)))
    list_resp = await client.get("/tasks")
    get_resp = await client.get(f"/tasks/{task_id}")
    update_resp = await client.patch(f"/tasks/{task_id}", json={"status": "DONE"})
    delete_resp = await client.delete(f"/tasks/{task_id}")

    assert create.status_code == 401
    assert list_resp.status_code == 401
    assert get_resp.status_code == 401
    assert update_resp.status_code == 401
    assert delete_resp.status_code == 401
