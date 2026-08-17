"""Tests for BirthdayEmailJob orchestration (Workflow 9, BR-20, BR-21) using a
fake repository/session/sender — no real DB or SMTP server involved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID, uuid4

import pytest

from app.auth.birthday_job import BirthdayEmailJob, BirthdayJobRunSummary
from app.auth.email_sender import EmailDeliveryError


@dataclass
class _FakeUser:
    id: UUID
    email: str
    first_name: str


@dataclass
class _FakeRepo:
    matches: list[_FakeUser]
    marked_sent: list[tuple[UUID, date]] = field(default_factory=list)

    async def get_birthday_matches(self, month: int, day: int, today: date) -> list[_FakeUser]:
        return self.matches

    async def mark_birthday_email_sent(self, user_id: UUID, sent_at: date) -> None:
        self.marked_sent.append((user_id, sent_at))


@dataclass
class _FakeSession:
    commit_count: int = 0

    async def commit(self) -> None:
        self.commit_count += 1


@dataclass
class _FakeSender:
    fail_for: set[str] = field(default_factory=set)
    sent: list[tuple[str, str, str]] = field(default_factory=list)

    async def send(self, to: str, subject: str, body: str) -> None:
        if to in self.fail_for:
            raise EmailDeliveryError(f"simulated failure for {to}")
        self.sent.append((to, subject, body))


def _job() -> BirthdayEmailJob:
    # `_process` never touches self._settings — only `run()` does (to build
    # the real EmailSender), so any placeholder is fine for these tests.
    return BirthdayEmailJob(settings=object())


@pytest.mark.asyncio
async def test_sends_to_every_matched_user_and_records_idempotency() -> None:
    users = [_FakeUser(uuid4(), "a@example.com", "A"), _FakeUser(uuid4(), "b@example.com", "B")]
    repo = _FakeRepo(matches=users)
    sender = _FakeSender()
    session = _FakeSession()
    today = date(2026, 8, 17)

    summary = await _job()._process(repo, sender, session, today)

    assert summary == BirthdayJobRunSummary(matched_count=2, sent_count=2, failed_count=0)
    assert {to for to, *_ in sender.sent} == {"a@example.com", "b@example.com"}
    assert {uid for uid, _ in repo.marked_sent} == {u.id for u in users}
    assert all(sent_at == today for _, sent_at in repo.marked_sent)
    assert session.commit_count == 2


@pytest.mark.asyncio
async def test_email_content_uses_the_fixed_template() -> None:
    """BR-22."""
    users = [_FakeUser(uuid4(), "a@example.com", "Ada")]
    repo = _FakeRepo(matches=users)
    sender = _FakeSender()
    session = _FakeSession()

    await _job()._process(repo, sender, session, date(2026, 8, 17))

    to, subject, body = sender.sent[0]
    assert subject == "Happy Birthday, Ada!"
    assert "Ada" in body


@pytest.mark.asyncio
async def test_one_user_failure_does_not_abort_the_run() -> None:
    """BR-21: per-user failure isolation."""
    failing_user = _FakeUser(uuid4(), "fail@example.com", "F")
    ok_user = _FakeUser(uuid4(), "ok@example.com", "K")
    repo = _FakeRepo(matches=[failing_user, ok_user])
    sender = _FakeSender(fail_for={"fail@example.com"})
    session = _FakeSession()

    summary = await _job()._process(repo, sender, session, date(2026, 8, 17))

    assert summary == BirthdayJobRunSummary(matched_count=2, sent_count=1, failed_count=1)


@pytest.mark.asyncio
async def test_failed_send_is_not_marked_as_sent() -> None:
    """BR-20/BR-21: idempotency is only recorded on a successful send."""
    failing_user = _FakeUser(uuid4(), "fail@example.com", "F")
    repo = _FakeRepo(matches=[failing_user])
    sender = _FakeSender(fail_for={"fail@example.com"})
    session = _FakeSession()

    await _job()._process(repo, sender, session, date(2026, 8, 17))

    assert repo.marked_sent == []
    assert session.commit_count == 0


@pytest.mark.asyncio
async def test_no_matches_returns_a_zeroed_summary() -> None:
    repo = _FakeRepo(matches=[])
    sender = _FakeSender()
    session = _FakeSession()

    summary = await _job()._process(repo, sender, session, date(2026, 8, 17))

    assert summary == BirthdayJobRunSummary(matched_count=0, sent_count=0, failed_count=0)
