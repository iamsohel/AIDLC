"""FastAPI application composition root."""

from __future__ import annotations

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.auth.exception_handlers import EXCEPTION_HANDLERS
from app.auth.router import router as auth_router
from app.logging_config import configure_logging
from app.middleware import RequestIdMiddleware
from app.rate_limiter import limiter

configure_logging()

app = FastAPI(title="auth-api")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
for exc_type, handler in EXCEPTION_HANDLERS.items():
    app.add_exception_handler(exc_type, handler)

app.add_middleware(SlowAPIMiddleware)
app.add_middleware(RequestIdMiddleware)

app.include_router(auth_router)
