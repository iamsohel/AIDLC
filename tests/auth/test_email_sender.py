"""Tests for EmailSender (app/auth/email_sender.py) using a fake SMTP client —
no real network calls, per Requirements NFR-9.
"""

from __future__ import annotations

from email.message import EmailMessage

import pytest

from app.auth import email_sender as email_sender_module
from app.auth.email_sender import EmailDeliveryError, EmailSender


class _SharedFlakiness:
    """Simulates a flaky SMTP link: the next N send attempts across ANY
    client instance fail, mirroring a real dropped connection that a fresh
    reconnect may or may not recover from."""

    def __init__(self, fail_count: int = 0) -> None:
        self.remaining_failures = fail_count


class FakeSMTPClient:
    """Stands in for aiosmtplib.SMTP."""

    def __init__(self, hostname: str, port: int, use_tls: bool, flakiness: _SharedFlakiness) -> None:
        self.hostname = hostname
        self.port = port
        self.use_tls = use_tls
        self.logged_in = False
        self.quit_called = False
        self.sent_messages: list[EmailMessage] = []
        self._flakiness = flakiness

    async def connect(self) -> None:
        pass

    async def login(self, username: str, password: str) -> None:
        self.logged_in = True

    async def send_message(self, message: EmailMessage) -> None:
        if self._flakiness.remaining_failures > 0:
            self._flakiness.remaining_failures -= 1
            raise ConnectionError("simulated connection drop")
        self.sent_messages.append(message)

    async def quit(self) -> None:
        self.quit_called = True


def _install_fake_smtp(monkeypatch: pytest.MonkeyPatch, flakiness: _SharedFlakiness) -> list[FakeSMTPClient]:
    created: list[FakeSMTPClient] = []

    def factory(hostname: str, port: int, use_tls: bool) -> FakeSMTPClient:
        client = FakeSMTPClient(hostname, port, use_tls, flakiness)
        created.append(client)
        return client

    monkeypatch.setattr(email_sender_module.aiosmtplib, "SMTP", factory)
    return created


def _sender() -> EmailSender:
    return EmailSender(
        host="smtp.example.com",
        port=587,
        username="user",
        password="pass",
        from_address="noreply@example.com",
        use_tls=True,
    )


@pytest.mark.asyncio
async def test_send_success(monkeypatch: pytest.MonkeyPatch) -> None:
    clients = _install_fake_smtp(monkeypatch, _SharedFlakiness(fail_count=0))

    async with _sender() as sender:
        await sender.send("to@example.com", "Subject", "Body")

    assert len(clients) == 1
    assert clients[0].logged_in
    assert len(clients[0].sent_messages) == 1
    assert clients[0].sent_messages[0]["To"] == "to@example.com"
    assert clients[0].sent_messages[0]["Subject"] == "Subject"
    assert clients[0].quit_called


@pytest.mark.asyncio
async def test_send_reconnects_once_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """NFR Design Q4=A: a single reconnect attempt on a mid-run connection failure."""
    clients = _install_fake_smtp(monkeypatch, _SharedFlakiness(fail_count=1))

    async with _sender() as sender:
        await sender.send("to@example.com", "Subject", "Body")

    # First client's send failed and it was closed; a second client was
    # created for the reconnect attempt, and that one delivered the message.
    assert len(clients) == 2
    assert clients[0].sent_messages == []
    assert clients[0].quit_called
    assert len(clients[1].sent_messages) == 1


@pytest.mark.asyncio
async def test_send_raises_email_delivery_error_when_reconnect_also_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_smtp(monkeypatch, _SharedFlakiness(fail_count=2))

    async with _sender() as sender:
        with pytest.raises(EmailDeliveryError):
            await sender.send("to@example.com", "Subject", "Body")


@pytest.mark.asyncio
async def test_send_before_connect_raises_runtime_error() -> None:
    sender = _sender()

    with pytest.raises(RuntimeError):
        await sender.send("to@example.com", "Subject", "Body")


@pytest.mark.asyncio
async def test_reused_connection_serves_multiple_sends(monkeypatch: pytest.MonkeyPatch) -> None:
    clients = _install_fake_smtp(monkeypatch, _SharedFlakiness(fail_count=0))

    async with _sender() as sender:
        await sender.send("a@example.com", "Subject", "Body")
        await sender.send("b@example.com", "Subject", "Body")

    assert len(clients) == 1
    assert len(clients[0].sent_messages) == 2
