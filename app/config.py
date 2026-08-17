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
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    smtp_from_address: str
    smtp_use_tls: bool
    birthday_job_misfire_grace_seconds: int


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
        # SMTP is a hard startup dependency (NFR Requirements Clarification
        # Q1=B) — the app refuses to start if any of these are missing,
        # same tier as DATABASE_URL/JWT_SECRET above.
        smtp_host=_require("SMTP_HOST"),
        smtp_port=int(_require("SMTP_PORT")),
        smtp_username=_require("SMTP_USERNAME"),
        smtp_password=_require("SMTP_PASSWORD"),
        smtp_from_address=_require("SMTP_FROM_ADDRESS"),
        smtp_use_tls=os.environ.get("SMTP_USE_TLS", "true").lower() == "true",
        birthday_job_misfire_grace_seconds=int(
            os.environ.get("BIRTHDAY_JOB_MISFIRE_GRACE_SECONDS", str(23 * 3600))
        ),
    )
