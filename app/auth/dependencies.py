"""FastAPI dependency resolving the authenticated user from a bearer access token (BR-12)."""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.exceptions import ForbiddenError, InvalidOrExpiredTokenError
from app.auth.jwt_utils import decode_access_token
from app.auth.models import User
from app.auth.repository import UserRepository
from app.db import get_session

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    if credentials is None or not credentials.credentials:
        raise InvalidOrExpiredTokenError("Missing bearer token")

    claims = decode_access_token(credentials.credentials)

    user = await UserRepository(session).get_by_id(claims.sub)
    if user is None or user.deleted_at is not None:
        raise InvalidOrExpiredTokenError("Token subject does not exist")

    return user


async def get_current_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise ForbiddenError("Admin privileges required")
    return user
