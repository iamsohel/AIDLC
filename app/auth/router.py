"""Auth API router.

Endpoints are added incrementally, one per story — see
aidlc-docs/construction/plans/auth-api-code-generation-plan.md (Steps 9-29).
"""

from fastapi import APIRouter, Depends, Request, status

from app.auth.schemas import SignupRequest, UserPublic
from app.auth.service import AuthService
from app.config import get_settings
from app.rate_limiter import limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
@limiter.limit(get_settings().signup_rate_limit_per_ip)
async def signup(
    request: Request, payload: SignupRequest, service: AuthService = Depends(AuthService)
) -> UserPublic:
    """BR-16: per-IP rate limit applied declaratively before this handler runs."""
    user = await service.signup(payload.email, payload.first_name, payload.last_name, payload.password)
    return UserPublic.model_validate(user)
