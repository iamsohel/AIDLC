"""Tests for AuditLogService.record (SCRUM-61): fail-open behavior, single
retry (NFR Design Q2=A), and structured logging (FR-17) — exercised with a
fake independent-session factory/repository so no real DB write is needed to
prove the resilience behavior itself.
"""

from __future__ import annotations

import logging
from uuid import uuid4

import pytest

import app.audit.service as audit_service_module
from app.audit.models import LoginAuditEventType
from app.audit.service import AuditLogService


class _FakeAuditSession:
    async def commit(self) -> None:
        pass


class _FakeSessionContextManager:
    def __init__(self, session: _FakeAuditSession) -> None:
        self._session = session

    async def __aenter__(self) -> _FakeAuditSession:
        return self._session

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


class _FakeRepo:
    """Replaces LoginAuditLogRepository inside the service module. `create`'s
    behavior for each call is driven by `outcomes` (a list of "ok"/"raise"),
    consumed one per call — this is how tests script the failure/retry
    sequence without touching a real database."""

    call_count = 0

    def __init__(self, session: _FakeAuditSession, outcomes: list[str]) -> None:
        self._session = session
        self._outcomes = outcomes

    async def create(self, event_type: LoginAuditEventType, email: str, user_id: object, ip_address: str) -> None:
        type(self).call_count += 1
        outcome = self._outcomes.pop(0)
        if outcome == "raise":
            raise RuntimeError("simulated transient DB error")


@pytest.fixture(autouse=True)
def _reset_fake_repo_call_count() -> None:
    _FakeRepo.call_count = 0


def _patch_independent_session(monkeypatch: pytest.MonkeyPatch, outcomes: list[str]) -> AuditLogService:
    monkeypatch.setattr(
        audit_service_module, "async_session_factory", lambda: _FakeSessionContextManager(_FakeAuditSession())
    )
    monkeypatch.setattr(
        audit_service_module, "LoginAuditLogRepository", lambda session: _FakeRepo(session, outcomes)
    )
    return AuditLogService(None)  # session param is unused by record() — see BR-24 in service.py


@pytest.mark.asyncio
async def test_record_succeeds_on_first_attempt_no_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _patch_independent_session(monkeypatch, ["ok"])

    await service.record(LoginAuditEventType.SIGNIN_SUCCESS, "svc-test@example.com", uuid4(), "127.0.0.1")

    assert _FakeRepo.call_count == 1


@pytest.mark.asyncio
async def test_record_retries_once_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    """NFR Design Q2=A: one immediate retry before giving up."""
    service = _patch_independent_session(monkeypatch, ["raise", "ok"])

    await service.record(LoginAuditEventType.SIGNIN_SUCCESS, "retry-test@example.com", uuid4(), "127.0.0.1")

    assert _FakeRepo.call_count == 2


@pytest.mark.asyncio
async def test_record_fails_open_never_raises_after_exhausting_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    """BR-24: even if every attempt fails, record() must not raise — the
    caller's signin/logout flow must never be blocked by an audit failure."""
    service = _patch_independent_session(monkeypatch, ["raise", "raise"])

    await service.record(LoginAuditEventType.SIGNIN_FAILURE, "fail-open-test@example.com", None, "127.0.0.1")

    assert _FakeRepo.call_count == 2


@pytest.mark.asyncio
async def test_record_logs_failure_after_exhausting_retry(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    service = _patch_independent_session(monkeypatch, ["raise", "raise"])

    with caplog.at_level(logging.ERROR, logger="app.audit.service"):
        await service.record(LoginAuditEventType.SIGNIN_FAILURE, "log-failure-test@example.com", None, "127.0.0.1")

    assert any("Login audit write failed" in record.message for record in caplog.records)


@pytest.mark.asyncio
async def test_record_logs_success(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    """FR-17: dual recording — a structured log line accompanies every DB write."""
    service = _patch_independent_session(monkeypatch, ["ok"])

    with caplog.at_level(logging.INFO, logger="app.audit.service"):
        await service.record(
            LoginAuditEventType.SIGNIN_SUCCESS, "log-success-test@example.com", uuid4(), "127.0.0.1"
        )

    assert any("Login audit event recorded" in record.message for record in caplog.records)
