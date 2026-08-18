"""Auth API router.

Endpoints are added incrementally, one per story — see
aidlc-docs/construction/plans/auth-api-code-generation-plan.md (Steps 9-29).
"""

from fastapi import APIRouter, Depends, Request, status

from app.auth.schemas import (
    ForgotPasswordRequest,
    GenericAck,
    RefreshRequest,
    ResetPasswordRequest,
    SigninRequest,
    SignupRequest,
    TokenPair,
    UserPublic,
)
from app.auth.service import AuthService, normalize_email
from app.config import get_settings
from app.rate_limiter import (
    forgot_password_account_limiter,
    get_remote_address,
    limiter,
    parse_rate,
    signin_account_limiter,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
@limiter.limit(get_settings().signup_rate_limit_per_ip)
async def signup(
    request: Request, payload: SignupRequest, service: AuthService = Depends(AuthService)
) -> UserPublic:
    """BR-16: per-IP rate limit applied declaratively before this handler runs."""
    user = await service.signup(payload.email, payload.first_name, payload.last_name, payload.password)
    return UserPublic.model_validate(user)


@router.post("/signin", response_model=TokenPair)
@limiter.limit(get_settings().signin_rate_limit_per_ip)
async def signin(
    request: Request, payload: SigninRequest, service: AuthService = Depends(AuthService)
) -> TokenPair:
    """BR-14: per-IP limit applied declaratively (slowapi); per-account limit
    checked explicitly here since the account key is only available after the
    request body is parsed."""
    settings = get_settings()
    limit, window_seconds = parse_rate(settings.signin_rate_limit_per_account)
    signin_account_limiter.check(normalize_email(payload.email), limit=limit, window_seconds=window_seconds)

    ip_address = get_remote_address(request)
    access_token, refresh_token = await service.signin(payload.email, payload.password, ip_address)
    return TokenPair(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenPair)
async def refresh(payload: RefreshRequest, service: AuthService = Depends(AuthService)) -> TokenPair:
    access_token, refresh_token = await service.refresh_tokens(payload.refresh_token)
    return TokenPair(access_token=access_token, refresh_token=refresh_token)


@router.post("/forgot-password", response_model=GenericAck)
@limiter.limit(get_settings().forgot_password_rate_limit_per_ip)
async def forgot_password(
    request: Request, payload: ForgotPasswordRequest, service: AuthService = Depends(AuthService)
) -> GenericAck:
    """BR-9, BR-14: identical response regardless of whether the email matched
    an account; per-IP limit declarative, per-account limit checked explicitly."""
    settings = get_settings()
    limit, window_seconds = parse_rate(settings.forgot_password_rate_limit_per_account)
    forgot_password_account_limiter.check(
        normalize_email(payload.email), limit=limit, window_seconds=window_seconds
    )

    await service.request_password_reset(payload.email)
    return GenericAck()


@router.post("/reset-password", response_model=GenericAck)
async def reset_password(
    payload: ResetPasswordRequest, service: AuthService = Depends(AuthService)
) -> GenericAck:
    """BR-11: generic error on any validation failure (handled via exception_handlers)."""
    await service.reset_password(payload.reset_token, payload.new_password)
    return GenericAck()
