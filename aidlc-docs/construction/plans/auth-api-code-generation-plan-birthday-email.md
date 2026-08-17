# Code Generation Plan — Birthday Wish Email (unit: auth-api)

**Type**: Brownfield — modifies/extends existing files where noted, creates new files elsewhere. Never creates `_new`/`_modified` duplicate files.

**Traceability**: FR-10..FR-14, NFR-6..NFR-9 (`requirements.md`), BR-17..BR-22 (`business-rules.md`), Workflows 8-9 (`business-logic-model.md`), all `application-design/` and `nfr-design/` artifacts for this increment.

**Workspace root**: `E:\Code\AIDLC2` (per `aidlc-state.md`)

**Jira**: Epic [SCRUM-46](https://devsohel11.atlassian.net/browse/SCRUM-46) "Birthday Wish Email", project SCRUM. One Task per top-level step (SCRUM-47..SCRUM-57), sub-steps as an in-description checklist. Status flow: To Do → In Progress → Done (GitHub push/PR integration remains deferred, per the original auth-api plan).

---

## Step 1: Data Model & Migration — [SCRUM-47](https://devsohel11.atlassian.net/browse/SCRUM-47)
- [x] 1.1 Extend `app/auth/models.py` `User`: add `date_of_birth: date | None` (nullable) and `last_birthday_email_sent_at: date | None` (nullable)
- [x] 1.2 Add a plain index on `date_of_birth` (per NFR Design Q2=A)
- [x] 1.3 Generate Alembic migration (`alembic revision --autogenerate`) adding the two columns + index to the `user` table

## Step 2: Configuration — [SCRUM-48](https://devsohel11.atlassian.net/browse/SCRUM-48)
- [x] 2.1 Extend `app/config.py` `Settings`: add required SMTP fields (`smtp_host`, `smtp_port`, `smtp_username`, `smtp_password`, `smtp_from_address`, `smtp_use_tls`) via `_require()` — fail-fast at startup if missing (NFR Requirements Clarification Q1=B)
- [x] 2.2 Add `birthday_job_misfire_grace_seconds` (optional, sensible default e.g. 3600×23 — same-day grace window) to `Settings`
- [x] 2.3 (added during generation) `.env`/`.env.example` updated with SMTP + misfire-grace vars; `tests/conftest.py` given SMTP env defaults; `pyproject.toml` + `uv sync` for `aiosmtplib`/`apscheduler`

## Step 3: Repository Layer — [SCRUM-49](https://devsohel11.atlassian.net/browse/SCRUM-49)
- [x] 3.1 Extend `app/auth/repository.py` `UserRepository.update_profile` to accept `date_of_birth`
- [x] 3.2 Add `UserRepository.get_birthday_matches(month: int, day: int, today: date) -> list[User]` — excludes soft-deleted (`deleted_at`) and users already emailed this calendar year (BR-18, BR-19, BR-20). BR-18's leap-day rule falls out of plain month/day equality for free (documented in the method docstring), no separate branch needed.
- [x] 3.3 Add `UserRepository.mark_birthday_email_sent(user_id: UUID, sent_at: date) -> None`

## Step 4: Business Logic — EmailSender — [SCRUM-50](https://devsohel11.atlassian.net/browse/SCRUM-50)
- [x] 4.1 Create `app/auth/email_sender.py`: `EmailSender` class wrapping `aiosmtplib`, constructed from SMTP settings, `async def send(to, subject, body)`, connection-per-run reuse (async context manager `connect`/`close`) with single reconnect-on-failure (NFR Design Q4=A); `EmailDeliveryError` for callers to catch

## Step 5: Business Logic — BirthdayEmailJob — [SCRUM-51](https://devsohel11.atlassian.net/browse/SCRUM-51)
- [x] 5.1 Create `app/auth/birthday_job.py`: `BirthdayEmailJob` class — `async def run()` implementing Workflow 9 (resolve Asia/Dhaka today, query matches, send + mark-sent per user with per-user commit, per-user failure isolation, `job_run_id` correlation logging reusing `request_id_var`, structured run-summary log per BR-21)
- [x] 5.2 Fixed email template per BR-22 (`"Happy Birthday, {first_name}!"` subject + short greeting body)

## Step 6: Business Logic — BirthdayScheduler — [SCRUM-52](https://devsohel11.atlassian.net/browse/SCRUM-52)
- [x] 6.1 Create `app/auth/scheduler.py`: `start(app)`/`shutdown(app)` functions wrapping `APScheduler` `AsyncIOScheduler`, cron trigger `hour=0, minute=0` timezone `Asia/Dhaka` (via `zoneinfo`), `misfire_grace_time` configured (NFR Design Q1=A); scheduler instance stored on `app.state.birthday_scheduler`

## Step 7: Wiring — [SCRUM-53](https://devsohel11.atlassian.net/browse/SCRUM-53)
- [x] 7.1 Add a `lifespan` async context manager to `app/main.py` calling `scheduler.start(app)` on startup and `scheduler.shutdown(app)` on shutdown (none existed today); httpx's `ASGITransport` used by the test client does not trigger lifespan events, so the scheduler never actually runs during the test suite

## Step 8: API Layer — Self-Service Profile (`app/users`) — [SCRUM-54](https://devsohel11.atlassian.net/browse/SCRUM-54)
- [x] 8.1 Extend `app/users/schemas.py`: `UserUpdateRequest.date_of_birth` (with a shared `field_validator` for BR-17), `UserProfile.date_of_birth`, `AdminUserView.date_of_birth`
- [x] 8.2 Extend `app/users/service.py`: `UserService.update_own_profile` and `UserService.update_user` pass `date_of_birth` through to `UserRepository.update_profile`; both routers (`app/users/router.py`, `app/users/admin_router.py`) updated to pass `payload.date_of_birth`

## Step 9: Business Logic Unit Tests — [SCRUM-55](https://devsohel11.atlassian.net/browse/SCRUM-55)
- [x] 9.1 `tests/auth/test_birthday_matching.py`: BR-18 month/day matching including the leap-day case, BR-19 soft-delete exclusion, BR-20 per-calendar-year idempotency exclusion — 7 tests, all passing against the test DB (required stamping+upgrading the test DB's Alembic revision, which had drifted to base since the test DB schema is normally created via `metadata.create_all`, not Alembic)
- [x] 9.2 `tests/auth/test_birthday_email_job.py`: refactored `BirthdayEmailJob.run()` to delegate to a new `_process(repo, sender, session, today)` method for testability; 5 tests with fake repo/session/sender — orchestration, template content, per-user failure isolation, idempotency-only-on-success, empty-match summary — all passing
- [x] 9.3 `tests/auth/test_email_sender.py`: `EmailSender.send` with a fake SMTP client (no real network calls) — success, single reconnect-on-failure, reconnect-also-fails raises `EmailDeliveryError`, send-before-connect raises `RuntimeError`, connection reuse across multiple sends — 5 tests, all passing

## Step 10: API Layer Unit/Integration Tests — [SCRUM-56](https://devsohel11.atlassian.net/browse/SCRUM-56)
- [x] 10.1 Extend `tests/users/test_self_service.py`: `PATCH /users/me` with valid `date_of_birth`, future-date rejection, >120-years-ago rejection (BR-17), `GET /users/me` echoes it back and defaults to `null` — 4 new tests, all passing. Full suite run: 81/82 passing; the 1 pre-existing failure (`test_reset_password_success_updates_password_and_revokes_all_sessions`) is unrelated to this increment — confirmed via `git diff` that `revoke_all_for_user`/reset-password logic was untouched by any step here; it belongs to the separately in-progress SCRUM-37 work that was already uncommitted before this increment started.

## Step 11: Documentation — [SCRUM-57](https://devsohel11.atlassian.net/browse/SCRUM-57)
- [x] 11.1 Create `aidlc-docs/construction/auth-api/code/birthday-email-summary.md` — markdown summary of files created/modified for this increment

---

## Dependencies to Add (`pyproject.toml`)
- `aiosmtplib`
- `apscheduler`

## Out of Scope (explicitly not built)
- No HTTP endpoint for triggering the job manually (FR-14)
- No admin UI/endpoint to view job-run history beyond structured logs
- No cross-day backfill for missed scheduler fires beyond the same-day misfire grace window
