"""Maps domain exceptions to generic HTTP responses (BR-15, SECURITY-09, SECURITY-15).

No stack traces or internal details are ever included. Unexpected exceptions
fail closed with a generic 500.
"""

from __future__ import annotations

import logging

from fastapi import Request, status
from fastapi.responses import JSONResponse

from app.auth.exceptions import (
    AuthError,
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    InvalidOrExpiredResetTokenError,
    InvalidOrExpiredTokenError,
    PasswordPolicyError,
)
from app.rate_limiter import AccountRateLimitExceeded

logger = logging.getLogger(__name__)

_STATUS_BY_EXCEPTION: dict[type[Exception], int] = {
    EmailAlreadyRegisteredError: status.HTTP_409_CONFLICT,
    PasswordPolicyError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidCredentialsError: status.HTTP_401_UNAUTHORIZED,
    InvalidOrExpiredTokenError: status.HTTP_401_UNAUTHORIZED,
    InvalidOrExpiredResetTokenError: status.HTTP_400_BAD_REQUEST,
}

_GENERIC_MESSAGE_BY_EXCEPTION: dict[type[Exception], str] = {
    EmailAlreadyRegisteredError: "This email is already registered.",
    PasswordPolicyError: "Password does not meet the minimum requirements.",
    InvalidCredentialsError: "Invalid credentials.",
    InvalidOrExpiredTokenError: "Authentication required.",
    InvalidOrExpiredResetTokenError: "Invalid or expired reset request.",
}


async def handle_auth_exception(request: Request, exc: AuthError) -> JSONResponse:
    exc_type = type(exc)
    status_code = _STATUS_BY_EXCEPTION.get(exc_type, status.HTTP_400_BAD_REQUEST)
    message = _GENERIC_MESSAGE_BY_EXCEPTION.get(exc_type, "Request could not be processed.")
    return JSONResponse(status_code=status_code, content={"detail": message})


async def handle_account_rate_limit_exceeded(request: Request, exc: AccountRateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "Too many requests. Please try again later."},
    )


async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception processing request")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred."},
    )


EXCEPTION_HANDLERS = {
    AuthError: handle_auth_exception,
    AccountRateLimitExceeded: handle_account_rate_limit_exceeded,
    Exception: handle_unexpected_exception,
}
