"""AuditLogService — orchestrates both the write path (called from AuthService)
and the read path (called from AuditRouter) for login audit events.

BR-24 (fail-open): `record` writes via its own independent DB session, opened
from `async_session_factory` directly rather than the caller's injected
session — a write failure here can never roll back or block the primary
signin/logout action. NFR Design Q1=A: the write is `await`ed inline by the
caller (not fire-and-forget) so the audit row exists by the time the caller's
response returns. NFR Design Q2=A: one immediate retry (fresh session) is
attempted before giving up and logging the failure separately.
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.audit.models import LoginAuditEventType, LoginAuditLog
from app.audit.repository import LoginAuditLogRepository
from app.db import async_session_factory, get_session

logger = logging.getLogger(__name__)


class AuditLogService:
    def __init__(self, session: AsyncSession = Depends(get_session)) -> None:
        # `session` (the caller's request-scoped session) is accepted for DI
        # consistency with every other service in this project, but `record`
        # deliberately does NOT use it — see BR-24 in the module docstring.
        self._session = session

    async def record(
        self, event_type: LoginAuditEventType, email: str, user_id: UUID | None, ip_address: str
    ) -> None:
        for attempt in (1, 2):
            try:
                async with async_session_factory() as audit_session:
                    repo = LoginAuditLogRepository(audit_session)
                    await repo.create(event_type, email, user_id, ip_address)
                    await audit_session.commit()
                logger.info(
                    "Login audit event recorded: event_type=%s email=%s user_id=%s ip_address=%s",
                    event_type.value,
                    email,
                    user_id,
                    ip_address,
                )
                return
            except Exception:
                if attempt == 2:
                    logger.error(
                        "Login audit write failed after retry: event_type=%s email=%s ip_address=%s",
                        event_type.value,
                        email,
                        ip_address,
                        exc_info=True,
                    )

    async def list_events(self, limit: int, offset: int) -> tuple[list[LoginAuditLog], int]:
        repo = LoginAuditLogRepository(self._session)
        items = await repo.list_recent(limit=limit, offset=offset)
        total = await repo.count()
        return items, total
