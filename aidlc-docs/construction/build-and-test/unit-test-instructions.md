# Unit Test Execution

**Scope note**: Covers the **Birthday Wish Email** increment's unit tests. The broader `auth-api` unit's original test suite (signup/signin/refresh/forgot-password/reset-password/deactivation) already exists in `tests/auth/` and `tests/users/` from the separately in-progress SCRUM-16..44 work and is exercised by the same commands below — this file will be expanded with that work's own instructions once it's marked complete.

## Run Unit Tests

### 1. Prerequisites
A test database must exist and be reachable. `tests/conftest.py` defaults to:
```
postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test
```
override via `TEST_DATABASE_URL` if different. The test suite provisions its own schema via `SQLModel.metadata.create_all` per test run — but if the test database predates this increment's migration, it must first be brought up to date once:
```bash
DATABASE_URL="postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test" uv run alembic stamp c1f365c64807
DATABASE_URL="postgresql+asyncpg://auth_api:changeme@localhost:5432/auth_api_test" uv run alembic upgrade head
```
(Only needed once per existing test database — a freshly created one doesn't need this.)

### 2. Execute This Increment's Unit Tests
```bash
uv run pytest tests/auth/test_birthday_matching.py tests/auth/test_birthday_email_job.py tests/auth/test_email_sender.py -v
```

### 3. Execute the Full Suite
```bash
uv run pytest -q
```

### Review Test Results
- **Expected (this increment)**: 17/17 new tests pass — 7 in `test_birthday_matching.py`, 5 in `test_birthday_email_job.py`, 5 in `test_email_sender.py`, plus 4 additional tests in `tests/users/test_self_service.py` for `date_of_birth`
- **Full suite, as of this increment**: 81/82 passing. The 1 known failure, `tests/auth/test_reset_password.py::test_reset_password_success_updates_password_and_revokes_all_sessions`, is pre-existing and unrelated to this increment (confirmed via `git diff` — no reset-password/`revoke_all_for_user` code was touched here); it belongs to the separately in-progress SCRUM-37 work
- **Test Report Location**: pytest's own stdout/stderr output; no separate coverage report is configured in this project

### Fix Failing Tests
If a birthday-email-related test fails:
1. Re-run just that file with `-v` for detail
2. Check whether it's a real regression in this increment's code (`app/auth/birthday_job.py`, `app/auth/email_sender.py`, `app/auth/repository.py`) vs. a test-database migration-state issue (see Prerequisites above)
3. Fix and re-run until green

If a pre-existing (non-birthday) test fails, that belongs to the other in-progress work stream — do not fix it as part of this increment's scope without confirming with the user first.

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

**Scope note**: Signin only (see `build-instructions.md` for the deferred-logout note).

### Execute This Increment's Unit Tests
```bash
uv run pytest tests/audit/test_login_audit_repository.py tests/audit/test_audit_log_service.py -v
```

### Review Test Results
- **Expected (this increment)**: 10/10 new unit tests pass — 5 in `test_login_audit_repository.py`, 5 in `test_audit_log_service.py`
- **Full suite, as of this increment**: 98/99 passing. The 1 known failure, `tests/auth/test_reset_password.py::test_reset_password_success_updates_password_and_revokes_all_sessions`, is the same pre-existing failure flagged during the Birthday Wish Email increment — unrelated to this increment (confirmed via `git diff` — `AuthService.signin` gained an `ip_address` parameter and audit calls, but `reset_password`/`revoke_all_for_user` were not touched); belongs to the separately in-progress SCRUM-37 work

### Fix Failing Tests (addition)
If a login-audit-related test fails, check `app/audit/service.py`'s independent-session logic (NFR Design Q1=A/Q2=A) and `AuthService.signin`'s three audit call sites (unknown email, wrong password, success) first.

---

## Feature Increment: Tasks CRUD (added 2026-08-19)

### Execute This Increment's Unit Tests
```bash
uv run pytest tests/tasks/test_task_repository.py tests/tasks/test_task_service.py -v
```

### Review Test Results
- **Expected (this increment)**: 18/18 new unit tests pass — 6 in `test_task_repository.py`, 12 in `test_task_service.py`
- **Full suite, as of this increment**: 134/134 passing (100%) — no known failures. The previously-tracked `test_reset_password_success_updates_password_and_revokes_all_sessions` failure was fixed during the Login Audit Logging increment's PRGATE-01 pass and has stayed fixed. Two additional pre-existing flaky tests (`test_task_repository.py::test_list_paginated_orders_most_recently_created_first` and `tests/audit/test_login_audit_repository.py::test_list_recent_orders_most_recent_first`) were found and fixed during this increment's own Code Generation — both asserted "most-recent-first" ordering after creating rows in a tight loop, relying on wall-clock timestamps that could tie under full-suite load; fixed by constructing rows with explicit, distinct timestamps (test-determinism fix only, no application behavior change)

### Fix Failing Tests (addition)
If a task-related test fails, check `app/tasks/service.py`'s assignee/date-range validation and assignee-or-admin authorization logic (`_validate_assignee`, `_validate_date_range`, `_check_assignee_or_admin`) first — most business-rule enforcement (BR-29..BR-35) lives there, not in the router or repository.
