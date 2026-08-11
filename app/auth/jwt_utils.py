"""JWT access/refresh token issuance and validation (BR-5, BR-6).

HS256, python-jose. Claims: sub (user id), exp, iat, jti (unique token
identifier — used by RefreshTokenRepository for revocation tracking), and a
"type" claim ("access"/"refresh") so a token minted for one purpose cannot be
used as the other.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from jose import ExpiredSignatureError, JWTError, jwt

from app.auth.exceptions import InvalidOrExpiredTokenError
from app.config import get_settings

_ALGORITHM = "HS256"


@dataclass(frozen=True)
class TokenClaims:
    sub: UUID
    exp: datetime
    iat: datetime
    jti: str
    type: str


def _encode(user_id: UUID, lifetime_seconds: int, token_type: str) -> tuple[str, str]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    jti = str(uuid4())
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(seconds=lifetime_seconds),
        "jti": jti,
        "type": token_type,
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm=_ALGORITHM)
    return token, jti


def create_access_token(user_id: UUID) -> str:
    settings = get_settings()
    token, _ = _encode(user_id, settings.access_token_lifetime_seconds, "access")
    return token


def create_refresh_token(user_id: UUID) -> tuple[str, str]:
    settings = get_settings()
    return _encode(user_id, settings.refresh_token_lifetime_seconds, "refresh")


def _decode(token: str, expected_type: str) -> TokenClaims:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[_ALGORITHM])
    except (ExpiredSignatureError, JWTError) as exc:
        raise InvalidOrExpiredTokenError("Token is invalid or expired") from exc

    if payload.get("type") != expected_type:
        raise InvalidOrExpiredTokenError("Token type mismatch")

    try:
        return TokenClaims(
            sub=UUID(payload["sub"]),
            exp=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            iat=datetime.fromtimestamp(payload["iat"], tz=timezone.utc),
            jti=payload["jti"],
            type=payload["type"],
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise InvalidOrExpiredTokenError("Token payload is malformed") from exc


def decode_access_token(token: str) -> TokenClaims:
    return _decode(token, "access")


def decode_refresh_token(token: str) -> TokenClaims:
    return _decode(token, "refresh")
