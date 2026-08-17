"""EmailSender — general-purpose SMTP email delivery utility.

Not birthday-specific (Application Design Q3=A): any future feature (e.g.
upgrading the DEV-MODE password-reset logging to real email) can reuse this
directly. Per NFR Design Q4=A, a caller opens one connection and reuses it
across a batch of sends (see BirthdayEmailJob), with a single reconnect
attempt here if the shared connection has gone stale mid-batch.
"""

from __future__ import annotations

from email.message import EmailMessage

import aiosmtplib

from app.config import Settings


class EmailDeliveryError(Exception):
    """Raised when EmailSender fails to deliver a message via SMTP, even after
    the single reconnect attempt. Not an AuthError — this is an internal,
    non-HTTP-facing failure handled by the caller (e.g. BirthdayEmailJob's
    per-user failure isolation, BR-21), never surfaced through
    GlobalExceptionHandlers."""


class EmailSender:
    def __init__(
        self, host: str, port: int, username: str, password: str, from_address: str, use_tls: bool
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._from_address = from_address
        self._use_tls = use_tls
        self._client: aiosmtplib.SMTP | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> EmailSender:
        return cls(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password,
            from_address=settings.smtp_from_address,
            use_tls=settings.smtp_use_tls,
        )

    async def connect(self) -> None:
        client = aiosmtplib.SMTP(hostname=self._host, port=self._port, use_tls=self._use_tls)
        await client.connect()
        await client.login(self._username, self._password)
        self._client = client

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.quit()
            except aiosmtplib.SMTPException:
                pass  # connection already unusable, nothing to clean up
            self._client = None

    async def __aenter__(self) -> EmailSender:
        await self.connect()
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        await self.close()

    async def send(self, to: str, subject: str, body: str) -> None:
        if self._client is None:
            raise RuntimeError("EmailSender.send called before connect()")

        message = EmailMessage()
        message["From"] = self._from_address
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)

        try:
            await self._client.send_message(message)
        except (aiosmtplib.SMTPException, ConnectionError, OSError):
            # Single reconnect attempt (NFR Design Q4=A) — the shared
            # connection may have dropped/gone stale mid-run; try once more
            # before giving up on this recipient.
            try:
                await self.close()
                await self.connect()
                await self._client.send_message(message)
            except Exception as retry_exc:
                raise EmailDeliveryError(f"Failed to send email to {to}") from retry_exc
