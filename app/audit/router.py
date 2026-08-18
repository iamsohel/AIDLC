"""Admin login-audit API router — deny-by-default, admin-only (SECURITY-08)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.audit.schemas import LoginAuditLogListResponse, LoginAuditLogView
from app.audit.service import AuditLogService
from app.auth.dependencies import get_current_admin_user

router = APIRouter(prefix="/admin/audit", tags=["admin-audit"], dependencies=[Depends(get_current_admin_user)])


@router.get("/logins", response_model=LoginAuditLogListResponse)
async def list_login_audit_events(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: AuditLogService = Depends(AuditLogService),
) -> LoginAuditLogListResponse:
    """BR-27: plain pagination only, no filters."""
    items, total = await service.list_events(limit=limit, offset=offset)
    return LoginAuditLogListResponse(
        items=[LoginAuditLogView.model_validate(item) for item in items], total=total, limit=limit, offset=offset
    )
