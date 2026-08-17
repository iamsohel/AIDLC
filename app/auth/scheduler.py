"""BirthdayScheduler — thin APScheduler wiring for the daily birthday-email
job. The codebase's first background job runner; the scheduling equivalent
of how RateLimiter wires slowapi into the app.
"""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI

from app.auth.birthday_job import BirthdayEmailJob
from app.config import get_settings

logger = logging.getLogger(__name__)

_DHAKA_TZ = ZoneInfo("Asia/Dhaka")
_JOB_ID = "birthday_email_job"


def start(app: FastAPI) -> None:
    settings = get_settings()
    job = BirthdayEmailJob(settings)

    scheduler = AsyncIOScheduler(timezone=_DHAKA_TZ)
    scheduler.add_job(
        job.run,
        trigger=CronTrigger(hour=0, minute=0, timezone=_DHAKA_TZ),
        id=_JOB_ID,
        # Same-day catch-up if the app is down at the exact 00:00 Asia/Dhaka
        # trigger (NFR Design Q1=A) — no cross-day backfill beyond this window.
        misfire_grace_time=settings.birthday_job_misfire_grace_seconds,
    )
    scheduler.start()

    app.state.birthday_scheduler = scheduler
    logger.info("BirthdayScheduler started (daily 00:00 Asia/Dhaka)")


def shutdown(app: FastAPI) -> None:
    scheduler: AsyncIOScheduler | None = getattr(app.state, "birthday_scheduler", None)
    if scheduler is not None:
        scheduler.shutdown(wait=False)
        app.state.birthday_scheduler = None
        logger.info("BirthdayScheduler stopped")
