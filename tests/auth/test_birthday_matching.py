"""Tests for birthday-matching repository logic (BR-18, BR-19, BR-20)."""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.auth.repository import UserRepository


async def _make_user(repo: UserRepository, email: str, date_of_birth: date | None) -> User:
    user = await repo.create(email=email, first_name="A", last_name="B", password_hash="hash")
    if date_of_birth is not None:
        await repo.update_profile(user.id, date_of_birth=date_of_birth)
    return user


@pytest.mark.asyncio
async def test_matches_users_with_same_month_and_day(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    today = date(2026, 8, 17)
    await _make_user(repo, "match@example.com", date(1990, 8, 17))
    await _make_user(repo, "no-match@example.com", date(1990, 8, 18))
    await db_session.commit()

    matches = await repo.get_birthday_matches(today.month, today.day, today)

    assert {u.email for u in matches} == {"match@example.com"}


@pytest.mark.asyncio
async def test_users_with_no_date_of_birth_never_match(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    today = date(2026, 8, 17)
    await _make_user(repo, "no-dob@example.com", None)
    await db_session.commit()

    matches = await repo.get_birthday_matches(today.month, today.day, today)

    assert matches == []


@pytest.mark.asyncio
async def test_leap_day_user_does_not_match_feb_28_in_non_leap_year(db_session: AsyncSession) -> None:
    """BR-18: a Feb-29 birthday is not shifted to Feb 28 in a non-leap year."""
    repo = UserRepository(db_session)
    await _make_user(repo, "leapling@example.com", date(1996, 2, 29))
    await db_session.commit()

    non_leap_year_today = date(2026, 2, 28)
    matches = await repo.get_birthday_matches(
        non_leap_year_today.month, non_leap_year_today.day, non_leap_year_today
    )

    assert matches == []


@pytest.mark.asyncio
async def test_leap_day_user_matches_on_feb_29_in_a_leap_year(db_session: AsyncSession) -> None:
    """BR-18: a Feb-29 birthday only matches when today is itself Feb 29."""
    repo = UserRepository(db_session)
    await _make_user(repo, "leapling@example.com", date(1996, 2, 29))
    await db_session.commit()

    leap_year_today = date(2028, 2, 29)
    matches = await repo.get_birthday_matches(leap_year_today.month, leap_year_today.day, leap_year_today)

    assert {u.email for u in matches} == {"leapling@example.com"}


@pytest.mark.asyncio
async def test_soft_deleted_users_excluded(db_session: AsyncSession) -> None:
    """BR-19."""
    repo = UserRepository(db_session)
    today = date(2026, 8, 17)
    user = await _make_user(repo, "deleted@example.com", date(1990, 8, 17))
    await repo.soft_delete(user.id)
    await db_session.commit()

    matches = await repo.get_birthday_matches(today.month, today.day, today)

    assert matches == []


@pytest.mark.asyncio
async def test_user_already_emailed_this_year_is_excluded(db_session: AsyncSession) -> None:
    """BR-20: idempotency is per calendar year."""
    repo = UserRepository(db_session)
    today = date(2026, 8, 17)
    user = await _make_user(repo, "already-sent@example.com", date(1990, 8, 17))
    await repo.mark_birthday_email_sent(user.id, date(2026, 8, 17))
    await db_session.commit()

    matches = await repo.get_birthday_matches(today.month, today.day, today)

    assert matches == []


@pytest.mark.asyncio
async def test_user_emailed_in_a_previous_year_is_eligible_again(db_session: AsyncSession) -> None:
    """BR-20: idempotency only blocks re-sends within the same calendar year."""
    repo = UserRepository(db_session)
    today = date(2026, 8, 17)
    user = await _make_user(repo, "eligible-again@example.com", date(1990, 8, 17))
    await repo.mark_birthday_email_sent(user.id, date(2025, 8, 17))
    await db_session.commit()

    matches = await repo.get_birthday_matches(today.month, today.day, today)

    assert {u.email for u in matches} == {"eligible-again@example.com"}
