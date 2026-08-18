"""Tests for US-2 Signin (SCRUM-29).

Traces to stories.md US-2 acceptance criteria and business-rules.md BR-4, BR-14.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

import app.audit.service as audit_service_module
from app.audit.models import LoginAuditEventType, LoginAuditLog
from app.auth.exceptions import InvalidCredentialsError
from app.auth.service import AuthService

SIGNUP_PAYLOAD = {
    "email": "signin-test@example.com",
    "first_name": "A",
    "last_name": "B",
    "password": "correcthorsebatterystaple",
}


async def _signup(client: AsyncClient, email: str = SIGNUP_PAYLOAD["email"]) -> None:
    payload = {**SIGNUP_PAYLOAD, "email": email}
    response = await client.post("/auth/signup", json=payload)
    assert response.status_code == 201, response.text


# --- Unit tests ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_signin_service_wrong_password_raises_generic_error(db_session: AsyncSession) -> None:
    """BR-4."""
    service = AuthService(db_session)
    await service.signup("unit-signin@example.com", "A", "B", "correcthorsebatterystaple")

    with pytest.raises(InvalidCredentialsError):
        await service.signin("unit-signin@example.com", "wrongpassword", "127.0.0.1")


@pytest.mark.asyncio
async def test_signin_service_unknown_email_raises_same_error_type(db_session: AsyncSession) -> None:
    """BR-4."""
    service = AuthService(db_session)
    with pytest.raises(InvalidCredentialsError):
        await service.signin("does-not-exist@example.com", "whatever123", "127.0.0.1")


# --- Integration tests ---------------------------------------------------------


@pytest.mark.asyncio
async def test_signin_happy_path_returns_token_pair(client: AsyncClient) -> None:
    """AC1."""
    await _signup(client)
    response = await client.post(
        "/auth/signin", json={"email": SIGNUP_PAYLOAD["email"], "password": SIGNUP_PAYLOAD["password"]}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]


@pytest.mark.asyncio
async def test_signin_success_writes_signin_success_audit_row(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """FR-15, BR-26: a successful signin writes a SIGNIN_SUCCESS row with the
    resolved user_id and the caller's IP address."""
    await _signup(client, email="audit-success@example.com")
    response = await client.post(
        "/auth/signin", json={"email": "audit-success@example.com", "password": SIGNUP_PAYLOAD["password"]}
    )
    assert response.status_code == 200, response.text

    rows = (
        await db_session.exec(
            select(LoginAuditLog).where(LoginAuditLog.email == "audit-success@example.com")
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].event_type == LoginAuditEventType.SIGNIN_SUCCESS
    assert rows[0].user_id is not None
    assert rows[0].ip_address


@pytest.mark.asyncio
async def test_signin_unknown_email_writes_signin_failure_audit_row_with_null_user_id(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """BR-26: an unknown-email failure records user_id=None — the no-enumeration
    guarantee (BR-4) is preserved in the HTTP response either way."""
    response = await client.post(
        "/auth/signin", json={"email": "no-such-account@example.com", "password": "whatever123"}
    )
    assert response.status_code == 401

    rows = (
        await db_session.exec(
            select(LoginAuditLog).where(LoginAuditLog.email == "no-such-account@example.com")
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].event_type == LoginAuditEventType.SIGNIN_FAILURE
    assert rows[0].user_id is None


@pytest.mark.asyncio
async def test_signin_wrong_password_writes_signin_failure_audit_row_with_user_id(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """BR-26: a wrong-password failure on a real account still populates
    user_id internally — never surfaced in the HTTP response (BR-4)."""
    await _signup(client, email="audit-wrong-password@example.com")
    response = await client.post(
        "/auth/signin", json={"email": "audit-wrong-password@example.com", "password": "wrongpassword"}
    )
    assert response.status_code == 401

    rows = (
        await db_session.exec(
            select(LoginAuditLog).where(LoginAuditLog.email == "audit-wrong-password@example.com")
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].event_type == LoginAuditEventType.SIGNIN_FAILURE
    assert rows[0].user_id is not None


@pytest.mark.asyncio
async def test_signin_audit_row_email_is_normalized_lowercase(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """BR-25: the audit record's email is normalized to lowercase, even when
    the client submits a mixed-case variant."""
    await _signup(client, email="mixedcase-audit@example.com")
    response = await client.post(
        "/auth/signin",
        json={"email": "MixedCase-Audit@Example.com", "password": SIGNUP_PAYLOAD["password"]},
    )
    assert response.status_code == 200, response.text

    rows = (
        await db_session.exec(
            select(LoginAuditLog).where(LoginAuditLog.email == "mixedcase-audit@example.com")
        )
    ).all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_signin_succeeds_even_when_audit_write_fails(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BR-24: signin must not be blocked by an audit write failure — verified
    end-to-end through the real HTTP path, not just against the isolated
    AuditLogService."""

    def _always_raise() -> None:
        raise RuntimeError("simulated audit DB outage")

    monkeypatch.setattr(audit_service_module, "async_session_factory", _always_raise)

    await _signup(client, email="audit-outage@example.com")
    response = await client.post(
        "/auth/signin", json={"email": "audit-outage@example.com", "password": SIGNUP_PAYLOAD["password"]}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]


@pytest.mark.asyncio
async def test_signin_wrong_password_and_unknown_email_return_identical_response(
    client: AsyncClient,
) -> None:
    """AC2: caller cannot distinguish 'email not found' from 'wrong password'."""
    await _signup(client, email="identical-error@example.com")

    wrong_password_response = await client.post(
        "/auth/signin", json={"email": "identical-error@example.com", "password": "wrongpassword"}
    )
    unknown_email_response = await client.post(
        "/auth/signin", json={"email": "totally-unregistered@example.com", "password": "wrongpassword"}
    )

    assert wrong_password_response.status_code == unknown_email_response.status_code == 401
    assert wrong_password_response.json() == unknown_email_response.json()


@pytest.mark.asyncio
async def test_signin_rate_limit_per_account(client: AsyncClient) -> None:
    """AC3: repeated failed signin attempts are throttled once the per-account limit is exceeded."""
    await _signup(client, email="rate-limited-signin@example.com")

    for i in range(5):
        response = await client.post(
            "/auth/signin",
            json={"email": "rate-limited-signin@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401, f"attempt {i} unexpected status: {response.text}"

    sixth = await client.post(
        "/auth/signin", json={"email": "rate-limited-signin@example.com", "password": "wrongpassword"}
    )
    assert sixth.status_code == 429
