# Integration Test Instructions

**Scope note**: Covers the **Birthday Wish Email** increment. This feature has no HTTP endpoint of its own (FR-14) — its only HTTP-level integration surface is the extended `PATCH`/`GET /users/me` self-service profile endpoints. The job/scheduler itself is exercised via unit tests with fakes (see `unit-test-instructions.md`), not HTTP integration tests, since it has no request/response cycle to test against.

## Purpose
Verify the `date_of_birth` field flows correctly through the full HTTP request/response cycle (router → service → repository → DB → response), and that the scheduler starts/stops cleanly as part of the app's real lifecycle.

## Test Scenarios

### Scenario 1: Set and Retrieve `date_of_birth` via the Self-Service API
- **Description**: A signed-in user sets their `date_of_birth` via `PATCH /users/me` and reads it back via `GET /users/me`
- **Setup**: Test DB migrated to this increment's revision (see `unit-test-instructions.md`); a signed-up + signed-in test user
- **Test Steps**: Already automated — `tests/users/test_self_service.py::test_update_my_profile_valid_date_of_birth_is_saved_and_echoed`
- **Expected Results**: `PATCH` returns `200` with `date_of_birth` in the response body; a subsequent `GET` returns the same value
- **Cleanup**: Handled automatically by the `db_session`/`client` fixtures (schema truncated after each test)

### Scenario 2: `date_of_birth` Validation Boundaries (BR-17)
- **Description**: Reject a future date and a date more than 120 years in the past
- **Setup**: Same as Scenario 1
- **Test Steps**: Automated — `test_update_my_profile_future_date_of_birth_rejected`, `test_update_my_profile_date_of_birth_over_120_years_ago_rejected`
- **Expected Results**: Both return `422` (Pydantic validation error), no DB write occurs
- **Cleanup**: N/A — no successful write to clean up

### Scenario 3: Scheduler Starts and Stops Cleanly with the App
- **Description**: Verify `app/main.py`'s new `lifespan` handler starts `BirthdayScheduler` on app startup and shuts it down on app shutdown, without raising, in a real (non-test-client) run
- **Setup**: Full `.env` configured (including all `SMTP_*` vars) per `build-instructions.md`; a real or dev SMTP catcher reachable at `SMTP_HOST`/`SMTP_PORT`
- **Test Steps** (manual — not automated, since httpx's `ASGITransport` used by the automated test client does not trigger lifespan events):
  1. `uv run uvicorn app.main:app`
  2. Confirm the log line `"BirthdayScheduler started (daily 00:00 Asia/Dhaka)"` appears at startup
  3. Stop the process (Ctrl+C)
  4. Confirm the log line `"BirthdayScheduler stopped"` appears at shutdown
- **Expected Results**: No exceptions during startup or shutdown; both log lines appear
- **Cleanup**: None required

### Scenario 4 (Manual, Optional): End-to-End Birthday Email Send
- **Description**: Exercise the full `BirthdayEmailJob.run()` path against a real SMTP catcher, outside the scheduler's midnight trigger, to visually confirm email content and delivery
- **Setup**: A local SMTP catcher (e.g. Mailhog/Mailpit) running and configured via `SMTP_*` env vars; at least one user with `date_of_birth` set to today's month/day (via Scenario 1) and `deleted_at IS NULL`
- **Test Steps**:
  1. In a Python shell with the app's environment loaded: `from app.auth.birthday_job import BirthdayEmailJob; from app.config import get_settings; import asyncio; asyncio.run(BirthdayEmailJob(get_settings()).run())`
  2. Check the SMTP catcher's inbox for the "Happy Birthday" email
- **Expected Results**: The matching user receives exactly one email with subject `"Happy Birthday, {first_name}!"`; running the same command again the same day sends nothing further (BR-20 idempotency)
- **Cleanup**: Clear the SMTP catcher's inbox; optionally reset the test user's `last_birthday_email_sent_at` via a direct DB update if repeating the scenario

## Setup Integration Test Environment (Automated Scenarios 1–2)

### 1. Start the Test Database
```bash
# PostgreSQL must already be running and reachable per tests/conftest.py's TEST_DATABASE_URL
DATABASE_URL="postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test" uv run alembic upgrade head
```

### 2. Configure Environment
`tests/conftest.py` sets `SMTP_*`/`JWT_SECRET`/`DATABASE_URL` defaults automatically — no manual env setup needed for the automated scenarios.

## Run Integration Tests

### 1. Execute
```bash
uv run pytest tests/users/test_self_service.py -v
```

### 2. Verify Service Interactions
- **Test Scenarios**: Scenario 1 and 2 above, plus all pre-existing self-service profile tests (name/email update, deactivation)
- **Expected Results**: All pass; `date_of_birth` round-trips correctly through router → service → repository → DB → response schema
- **Logs Location**: pytest stdout (structured JSON log lines from `RequestIdMiddleware`/`configure_logging` are captured per-test)

### 3. Cleanup
No manual cleanup needed for the automated scenarios — handled by test fixtures.

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

**Scope note**: Signin only (see `build-instructions.md`).

## Purpose (addition)
Verify a `SIGNIN_SUCCESS`/`SIGNIN_FAILURE` audit row is written for every signin attempt with the correct `user_id` (BR-26), and that `GET /admin/audit/logins` is admin-gated and paginated correctly (BR-27).

## Test Scenarios (addition)

### Scenario 5: Signin Writes the Correct Audit Row Per Outcome
- **Description**: Successful signin, unknown-email failure, and wrong-password failure each write exactly one `LoginAuditLog` row with the correct `event_type`/`user_id`
- **Setup**: Same as Scenario 1
- **Test Steps**: Already automated — `tests/auth/test_signin.py::test_signin_success_writes_signin_success_audit_row`, `test_signin_unknown_email_writes_signin_failure_audit_row_with_null_user_id`, `test_signin_wrong_password_writes_signin_failure_audit_row_with_user_id`
- **Expected Results**: Success → `SIGNIN_SUCCESS`, `user_id` populated. Unknown email → `SIGNIN_FAILURE`, `user_id IS NULL`. Wrong password (known email) → `SIGNIN_FAILURE`, `user_id` populated. The HTTP response is unaffected in all cases (BR-4 preserved)
- **Cleanup**: Handled automatically by the `db_session`/`client` fixtures

### Scenario 6: Admin Login Audit Listing — Access Control and Pagination
- **Description**: `GET /admin/audit/logins` rejects non-admins/unauthenticated callers and paginates correctly
- **Setup**: Same as Scenario 1, plus an admin-promoted test user (same bypass pattern as `tests/users/test_admin.py`)
- **Test Steps**: Already automated — `tests/audit/test_admin_audit_router.py` (4 tests)
- **Expected Results**: Non-admin → `403`; unauthenticated → `401`; admin → `200` with correctly paginated `items`/`total`/`limit`/`offset`
- **Cleanup**: Handled automatically by test fixtures

## Run Integration Tests (addition)

### Execute
```bash
uv run pytest tests/auth/test_signin.py tests/audit/test_admin_audit_router.py -v
```

### Verify Service Interactions (addition)
- **Test Scenarios**: Scenario 5 and 6 above
- **Expected Results**: All pass; audit rows are written via `AuditLogService`'s independent DB session (visible to the test's own `db_session` fixture since both point at the same Postgres test database, per read-committed isolation)

---

## Feature Increment: Tasks CRUD (added 2026-08-19)

## Purpose (addition)
Verify all 5 `/tasks` endpoints enforce authentication, validation (BR-29, BR-30, BR-32), and assignee-or-admin authorization (BR-32) correctly end-to-end, and that not-found precedes authorization for update/delete (BR-32).

## Test Scenarios (addition)

### Scenario 7: Task CRUD Happy Path
- **Description**: Create a task, list it, get it by id, update it (as assignee), delete it (as assignee)
- **Setup**: Same as Scenario 1, plus a second signed-up test user to act as assignee where needed
- **Test Steps**: Already automated — `tests/tasks/test_task_router.py` happy-path tests for all 5 endpoints
- **Expected Results**: `POST /tasks` → `201`; `GET /tasks` → `200` with paginated list; `GET /tasks/{id}` → `200`; `PATCH /tasks/{id}` → `200` with only provided fields changed; `DELETE /tasks/{id}` → `200`/`204` acknowledgment
- **Cleanup**: Handled automatically by the `db_session`/`client` fixtures

### Scenario 8: Task Validation Failures
- **Description**: Reject an unknown/deleted assignee, an invalid status value, and `end_date < start_date`
- **Setup**: Same as Scenario 7
- **Test Steps**: Already automated — validation-failure tests in `tests/tasks/test_task_router.py` (bad status, bad date range, unknown assignee, on both create and update)
- **Expected Results**: All return `422`, no DB write occurs
- **Cleanup**: N/A — no successful write to clean up

### Scenario 9: Task Authorization Matrix
- **Description**: `PATCH`/`DELETE /tasks/{id}` succeed for the assignee or an admin, fail with `403` for any other authenticated user, and a missing task returns `404` before the authorization check runs
- **Setup**: Same as Scenario 7, plus an admin-promoted test user (same bypass pattern as `tests/users/test_admin.py`)
- **Test Steps**: Already automated — authorization-matrix tests in `tests/tasks/test_task_router.py` and `tests/tasks/test_task_service.py`
- **Expected Results**: Assignee → success; admin (non-assignee) → success; neither → `403`; nonexistent task id → `404` regardless of caller
- **Cleanup**: Handled automatically by test fixtures

### Scenario 10: Unauthenticated Access Rejected
- **Description**: Every `/tasks` route rejects a request with no/invalid bearer token
- **Setup**: Same as Scenario 7, no auth header sent
- **Test Steps**: Already automated — unauthenticated tests in `tests/tasks/test_task_router.py` (one per route)
- **Expected Results**: `401` on all 5 endpoints
- **Cleanup**: N/A

## Run Integration Tests (addition)

### Execute
```bash
uv run pytest tests/tasks/test_task_router.py -v
```

### Verify Service Interactions (addition)
- **Test Scenarios**: Scenario 7-10 above
- **Expected Results**: All 15 tests pass; authorization decisions are made inside `TaskService` (not a router dependency, per Application Design Q2=A) and are exercised identically whether reached via the router or directly via `test_task_service.py`
