"""Typed settings loaded from environment variables (.env in local dev)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    access_token_lifetime_seconds: int
    refresh_token_lifetime_seconds: int
    signin_rate_limit_per_ip: str
    signin_rate_limit_per_account: str
    forgot_password_rate_limit_per_ip: str
    forgot_password_rate_limit_per_account: str
    signup_rate_limit_per_ip: str
    dev_mode: bool


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=_require("DATABASE_URL"),
        jwt_secret=_require("JWT_SECRET"),
        access_token_lifetime_seconds=int(os.environ.get("ACCESS_TOKEN_LIFETIME_SECONDS", "3600")),
        refresh_token_lifetime_seconds=int(os.environ.get("REFRESH_TOKEN_LIFETIME_SECONDS", "2592000")),
        signin_rate_limit_per_ip=os.environ.get("SIGNIN_RATE_LIMIT_PER_IP", "10/minute"),
        signin_rate_limit_per_account=os.environ.get("SIGNIN_RATE_LIMIT_PER_ACCOUNT", "5/15minutes"),
        forgot_password_rate_limit_per_ip=os.environ.get("FORGOT_PASSWORD_RATE_LIMIT_PER_IP", "10/minute"),
        forgot_password_rate_limit_per_account=os.environ.get(
            "FORGOT_PASSWORD_RATE_LIMIT_PER_ACCOUNT", "5/15minutes"
        ),
        signup_rate_limit_per_ip=os.environ.get("SIGNUP_RATE_LIMIT_PER_IP", "5/hour"),
        dev_mode=os.environ.get("DEV_MODE", "false").lower() == "true",
    )
