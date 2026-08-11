"""Auth API router.

Endpoints are added incrementally, one per story — see
aidlc-docs/construction/plans/auth-api-code-generation-plan.md (Steps 9-29).
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])
