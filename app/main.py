"""FastAPI application composition root."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.audit.router import router as admin_audit_router
from app.auth import scheduler
from app.auth.exception_handlers import EXCEPTION_HANDLERS
from app.auth.router import router as auth_router
from app.logging_config import configure_logging
from app.middleware import RequestIdMiddleware
from app.rate_limiter import limiter
from app.tasks.router import router as tasks_router
from app.users.admin_router import router as admin_users_router
from app.users.router import router as users_router

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    scheduler.start(app)
    try:
        yield
    finally:
        scheduler.shutdown(app)


app = FastAPI(title="auth-api", lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
for exc_type, handler in EXCEPTION_HANDLERS.items():
    app.add_exception_handler(exc_type, handler)

app.add_middleware(SlowAPIMiddleware)
app.add_middleware(RequestIdMiddleware)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(admin_users_router)
app.include_router(admin_audit_router)
app.include_router(tasks_router)
