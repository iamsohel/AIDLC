"""Data access layer for LoginAuditLog.

No business logic here — pure data access (repository pattern per
aidlc-docs/inception/application-design/component-methods.md).
"""

from __future__ import annotations

from uuid import UUID

from sqlmodel import desc, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.audit.models import LoginAuditEventType, LoginAuditLog


class LoginAuditLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, event_type: LoginAuditEventType, email: str, user_id: UUID | None, ip_address: str
    ) -> LoginAuditLog:
        row = LoginAuditLog(event_type=event_type, email=email, user_id=user_id, ip_address=ip_address)
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_recent(self, limit: int, offset: int) -> list[LoginAuditLog]:
        """BR-27: ordered most-recent-first, no filters."""
        result = await self._session.exec(
            select(LoginAuditLog).order_by(desc(LoginAuditLog.occurred_at)).offset(offset).limit(limit)
        )
        return list(result.all())

    async def count(self) -> int:
        result = await self._session.exec(select(func.count()).select_from(LoginAuditLog))
        return result.one()
