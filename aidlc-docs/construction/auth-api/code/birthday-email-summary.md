# Code Generation Summary — Birthday Wish Email (unit: auth-api)

Traces to FR-10..FR-14 / NFR-6..NFR-9 (`requirements.md`), BR-17..BR-22 (`business-rules.md`), Workflows 8-9 (`business-logic-model.md`), and all `application-design/`/`nfr-design/` artifacts for this increment. Full plan: `aidlc-docs/construction/plans/auth-api-code-generation-plan-birthday-email.md` (Jira Epic [SCRUM-46](https://devsohel11.atlassian.net/browse/SCRUM-46), Tasks SCRUM-47..SCRUM-57).

## Created

- `app/auth/email_sender.py` — `EmailSender`, `EmailDeliveryError`: general-purpose async SMTP delivery (aiosmtplib), connection-per-run reuse with a single reconnect attempt on failure
- `app/auth/birthday_job.py` — `BirthdayEmailJob`, `BirthdayJobRunSummary`: the daily orchestration (Workflow 9) — birthday matching, per-user send + idempotency commit, per-user failure isolation, `job_run_id` correlation logging, fixed email template (BR-22)
- `app/auth/scheduler.py` — `start(app)`/`shutdown(app)`: APScheduler `AsyncIOScheduler` wiring, cron `hour=0, minute=0` Asia/Dhaka, same-day misfire catch-up
- `alembic/versions/a3f9c2d81b47_add_birthday_fields_to_user.py` — migration adding `date_of_birth` (+ index) and `last_birthday_email_sent_at` to `user`
- `tests/auth/test_birthday_matching.py` — 7 tests (repository-level, real test DB)
- `tests/auth/test_birthday_email_job.py` — 5 tests (fake repo/session/sender)
- `tests/auth/test_email_sender.py` — 5 tests (fake SMTP client)

## Modified

- `app/auth/models.py` — `User` gains `date_of_birth: date | None` (indexed), `last_birthday_email_sent_at: date | None`
- `app/auth/repository.py` — `UserRepository.update_profile` accepts `date_of_birth`; added `get_birthday_matches(month, day, today)` and `mark_birthday_email_sent(user_id, sent_at)`
- `app/config.py` — `Settings` gains required SMTP fields (fail-fast via `_require`) and `birthday_job_misfire_grace_seconds`
- `app/main.py` — new `lifespan` context manager starting/stopping the scheduler (none existed before)
- `app/users/schemas.py` — `UserUpdateRequest`/`UserProfile`/`AdminUserView` gain `date_of_birth`; shared `field_validator` enforcing BR-17 (not future, ≤120 years past)
- `app/users/service.py` — `UserService.update_own_profile`/`update_user` pass `date_of_birth` through
- `app/users/router.py`, `app/users/admin_router.py` — pass `payload.date_of_birth` to the service layer
- `pyproject.toml` — added `aiosmtplib`, `apscheduler` (installed via `uv sync`)
- `.env`, `.env.example` — SMTP + misfire-grace config vars documented/added
- `tests/conftest.py` — SMTP env var defaults so the app (and its fail-fast startup check) can be imported in tests
- `tests/users/test_self_service.py` — 4 new tests for `date_of_birth` on `PATCH`/`GET /users/me`

## Operational Notes

- **SMTP is a hard startup dependency**: the app will not start without `SMTP_HOST`/`SMTP_PORT`/`SMTP_USERNAME`/`SMTP_PASSWORD`/`SMTP_FROM_ADDRESS` set (Clarification Q1=B). `.env.example` documents placeholder values pointing at a local dev SMTP catcher (e.g. Mailhog/Mailpit on port 1025) — replace with real values for actual delivery.
- **Test DB migration drift**: the test database (`auth_api_test`) is normally schema'd via `SQLModel.metadata.create_all`, not Alembic, so it had no `alembic_version` row. It was stamped at the prior head (`c1f365c64807`) and then upgraded to pick up the new migration — anyone else running tests against a stale local test DB will need to do the same (`alembic stamp c1f365c64807 && alembic upgrade head` with `DATABASE_URL` pointed at the test DB), or drop and let `create_all` rebuild it fresh.
- **No HTTP endpoint**: this feature has no router — it is purely scheduler-triggered (FR-14).

## Test Results

Full suite: 81/82 passing. The 1 failure (`tests/auth/test_reset_password.py::test_reset_password_success_updates_password_and_revokes_all_sessions`) is unrelated to this increment — confirmed via `git diff` that no reset-password/`revoke_all_for_user` logic was touched by any step here; it belongs to the separately in-progress SCRUM-37 work already uncommitted before this increment started.
