"""Rate limiting (BR-14, BR-16).

Two complementary mechanisms, both in-memory (no Redis, per NFR Design Q6):

1. **Per-IP** — `slowapi` `Limiter`, applied declaratively via `@limiter.limit(...)`
   on routes (signin, forgot-password, signup). This is evaluated before the
   route handler runs.
2. **Per-account** — `AccountRateLimiter`, a small in-memory sliding-window
   tracker keyed by the normalized email. Applied explicitly inside
   `AuthService` (signin, request_password_reset) because the account key is
   only available after the request body has been parsed, which is later
   than slowapi's per-IP check point. Not used for signup (BR-16: per-IP only
   — no account exists yet at signup time).
"""

from __future__ import annotations

import time
from collections import defaultdict

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)


class AccountRateLimitExceeded(Exception):
    """Raised when a per-account rate limit is exceeded."""


class AccountRateLimiter:
    """In-memory sliding-window limiter keyed by an arbitrary string (e.g. normalized email)."""

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        window_start = now - window_seconds
        hits = self._hits[key]
        hits[:] = [t for t in hits if t > window_start]
        if len(hits) >= limit:
            raise AccountRateLimitExceeded(f"Rate limit exceeded for key={key!r}")
        hits.append(now)


def parse_rate(rate: str) -> tuple[int, int]:
    """Parse a "N/unit" rate string (e.g. "5/15minutes", "10/minute") into (limit, window_seconds)."""
    count_str, _, unit = rate.partition("/")
    count = int(count_str)
    unit = unit.strip().lower()

    unit_seconds = {
        "second": 1,
        "seconds": 1,
        "minute": 60,
        "minutes": 60,
        "hour": 3600,
        "hours": 3600,
        "day": 86400,
        "days": 86400,
    }

    for suffix, seconds_per_unit in unit_seconds.items():
        if unit == suffix:
            return count, seconds_per_unit
        if unit.endswith(suffix) and unit[: -len(suffix)].isdigit():
            multiplier = int(unit[: -len(suffix)])
            return count, multiplier * seconds_per_unit

    raise ValueError(f"Unrecognized rate unit: {rate!r}")


signin_account_limiter = AccountRateLimiter()
forgot_password_account_limiter = AccountRateLimiter()
