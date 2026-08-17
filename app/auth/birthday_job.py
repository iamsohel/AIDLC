"""BirthdayEmailJob — sole orchestration component for the daily birthday-email
run (Workflow 9). Triggered by BirthdayScheduler's cron trigger — no HTTP
entrypoint exists for this feature (FR-14).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.email_sender import EmailDeliveryError, EmailSender
from app.auth.repository import UserRepository
from app.config import Settings
from app.db import async_session_factory
from app.logging_config import request_id_var

logger = logging.getLogger(__name__)

_DHAKA_TZ = ZoneInfo("Asia/Dhaka")


@dataclass(frozen=True)
class BirthdayJobRunSummary:
    matched_count: int
    sent_count: int
    failed_count: int


def _render_template(first_name: str) -> tuple[str, str]:
    """Fixed email template (BR-22) — not configurable in this scope."""
    subject = f"Happy Birthday, {first_name}!"
    body = f"Happy birthday, {first_name}! Wishing you a wonderful day from all of us."
    return subject, body


class BirthdayEmailJob:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def run(self) -> BirthdayJobRunSummary:
        # job_run_id correlation logging (NFR Design Q3=A) — reuses the same
        # contextvars-backed logging filter as the Request-ID Middleware,
        # just set for the duration of this scheduler-triggered run instead
        # of an HTTP request.
        job_run_id = f"job-run-{uuid4()}"
        token = request_id_var.set(job_run_id)
        try:
            today = datetime.now(_DHAKA_TZ).date()
            async with async_session_factory() as session:
                repo = UserRepository(session)
                async with EmailSender.from_settings(self._settings) as sender:
                    return await self._process(repo, sender, session, today)
        finally:
            request_id_var.reset(token)

    async def _process(
        self, repo: UserRepository, sender: EmailSender, session: AsyncSession, today: date
    ) -> BirthdayJobRunSummary:
        """The matching/sending/idempotency algorithm (Workflow 9), factored
        out of `run()` so tests can exercise it with a fake repository/session
        and a mocked EmailSender, without a real DB or SMTP server."""
        matches = await repo.get_birthday_matches(today.month, today.day, today)
        logger.info("Birthday email run starting: %d user(s) matched", len(matches))

        sent_count = 0
        failed_count = 0
        for user in matches:
            subject, body = _render_template(user.first_name)
            try:
                await sender.send(user.email, subject, body)
            except EmailDeliveryError:
                failed_count += 1
                logger.warning("Birthday email failed for user_id=%s", user.id)
                continue

            # Per-user commit immediately on success (BR-20/BR-21) — not
            # batched at the end, so a mid-run crash only re-processes
            # users not yet marked sent.
            await repo.mark_birthday_email_sent(user.id, today)
            await session.commit()
            sent_count += 1

        summary = BirthdayJobRunSummary(
            matched_count=len(matches), sent_count=sent_count, failed_count=failed_count
        )
        logger.info(
            "Birthday email run complete: matched=%d sent=%d failed=%d",
            summary.matched_count,
            summary.sent_count,
            summary.failed_count,
        )
        return summary
