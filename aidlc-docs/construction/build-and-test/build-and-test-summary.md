# Build and Test Summary

**Scope**: This summary covers the **Birthday Wish Email** increment only (per explicit user decision — see `aidlc-docs/audit.md`). The broader `auth-api` unit's original Code Generation (SCRUM-16..44: signup/signin/refresh/forgot-password/reset-password/deactivation) is still in progress as of this writing, so **the unit as a whole is not yet ready for Operations**. This file will be revisited and expanded once that work is confirmed complete.

## Build Status
- **Build Tool**: `uv` (Python 3.12)
- **Build Status**: Success — `uv sync` installs cleanly, including this increment's new dependencies (`aiosmtplib`, `apscheduler`)
- **Build Artifacts**: None beyond the `.venv` (interpreted Python app)
- **Build Time**: N/A (dependency install only, no compile step)

## Test Execution Summary

### Unit Tests
- **This increment**: 17 tests — `test_birthday_matching.py` (7), `test_birthday_email_job.py` (5), `test_email_sender.py` (5)
- **Passed**: 17
- **Failed**: 0
- **Coverage**: Not measured (no coverage tool configured in this project)
- **Status**: Pass

### Integration Tests
- **Test Scenarios**: 4 (see `integration-test-instructions.md`) — `date_of_birth` set/retrieve, BR-17 validation boundaries, scheduler lifespan start/stop, optional manual end-to-end send
- **Passed**: 2 automated scenarios pass (6 tests in `tests/users/test_self_service.py` covering `date_of_birth`); 2 scenarios (scheduler lifespan, manual end-to-end send) are manual/not automated, by design — the automated test client's `ASGITransport` doesn't trigger lifespan events, and a real SMTP catcher isn't part of the automated test environment
- **Status**: Pass (automated scope)

### Performance Tests
- **Status**: N/A — no formal performance/throughput targets exist for this project (local-dev/demo scope, inherited from the project-wide NFR decision); not applicable to a once-daily batch job with no defined SLA

### Additional Tests
- **Contract Tests**: N/A — single monolithic service, no inter-service contracts
- **Security Tests**: N/A (not separately exercised this increment) — SMTP credentials are environment-variable-only (never hardcoded), consistent with SECURITY-01/12; no new HTTP surface was introduced, so no new attack surface beyond the existing `PATCH /users/me` validation (BR-17) already covered by integration tests
- **E2E Tests**: See integration Scenario 4 (manual, optional)

## Full Suite Result (Whole Repository, as of this increment)
- **Total**: 82 tests
- **Passed**: 81
- **Failed**: 1 — `tests/auth/test_reset_password.py::test_reset_password_success_updates_password_and_revokes_all_sessions`
  - Confirmed via `git diff` unrelated to this increment: no reset-password or `revoke_all_for_user` code was touched by any step of this increment's work
  - Belongs to the separately in-progress SCRUM-37 story, which was already uncommitted/in-flight before this increment started

## Overall Status
- **Build**: Success
- **This Increment's Tests**: Pass (17/17 new, plus all touched pre-existing tests unaffected)
- **Ready for Operations**: **No, not as a whole unit.** The Birthday Wish Email increment itself is code-complete and tested. The `auth-api` unit overall is not ready for Operations until the separately in-progress SCRUM-16..44 work (and its 1 known pre-existing test failure) is resolved and its own Build and Test pass runs.

## Next Steps
- This increment: none — code-complete, tested, documented, and merged via PR
- Whole unit: resume/complete the original SCRUM-16..44 Code Generation, investigate and fix the pre-existing `test_reset_password_success_updates_password_and_revokes_all_sessions` failure, then run a full-unit Build and Test pass before considering Operations

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

**Scope**: This section covers the **Login Audit Logging** increment only, **scoped to signin** — `AuthService.logout`/`POST /auth/logout` (FR-7) does not exist yet in the codebase, so `LOGOUT_SUCCESS`/`LOGOUT_FAILURE` audit wiring is deferred until that separately in-progress work lands (see `aidlc-docs/construction/auth-api/code/login-audit-summary.md`). As with the Birthday Wish Email increment, the `auth-api` unit as a whole remains not yet ready for Operations.

### Build Status
- **Build Tool**: `uv` (Python 3.12) — no new dependencies
- **Build Status**: Success — `uv sync` unaffected; `alembic upgrade head` applies the new `loginauditlog` table cleanly
- **Build Artifacts**: None beyond `.venv`

### Test Execution Summary

#### Unit Tests
- **This increment**: 10 tests — `test_login_audit_repository.py` (5), `test_audit_log_service.py` (5)
- **Passed**: 10 / **Failed**: 0
- **Status**: Pass

#### Integration Tests
- **Test Scenarios**: 2 (Scenario 5, 6 in `integration-test-instructions.md`) — signin audit row per outcome (3 tests in `tests/auth/test_signin.py`), admin listing access control/pagination (4 tests in `tests/audit/test_admin_audit_router.py`)
- **Passed**: 7 / **Failed**: 0
- **Status**: Pass

#### Performance Tests
- **Status**: N/A — inherits the project-wide no-formal-target scope; one additional synchronous DB write + log line per signin call is not performance-tested against a specific number

#### Additional Tests
- **Contract Tests**: N/A — single monolithic service
- **Security Tests**: Not separately exercised beyond PRGATE-03 (to run before merge) — `GET /admin/audit/logins` reuses the existing `get_current_admin_user` dependency (SECURITY-08), covered by `test_non_admin_gets_403`/`test_unauthenticated_gets_401`; no plaintext secrets are logged (BR-28, verified by code review, not a dedicated test)
- **E2E Tests**: N/A — no new HTTP surface beyond the extended `/auth/signin` and the new `/admin/audit/logins`, both covered by integration tests above

### Full Suite Result (Whole Repository, as of this increment)
- **Total**: 99 tests
- **Passed**: 99
- **Failed**: 0
- **Pass rate**: 100% — clears the PR Readiness Gate's 80% threshold (PRGATE-01) with no exceptions

**Root-cause note (2026-08-18)**: `test_reset_password_success_updates_password_and_revokes_all_sessions` (previously the one pre-existing failure, carried forward from the Birthday Wish Email increment's Build and Test) was investigated per user decision at the PRGATE-01 checkpoint rather than left as an accepted exception. Root cause: the test asserted "all refresh tokens for the user are revoked" *after* calling `signin` again with the new password — that final signin legitimately issues a brand-new, unrevoked `RefreshToken`, so the assertion could never pass as originally ordered. This was a test-ordering defect, not an application bug in `revoke_all_for_user`/`reset_password`. Fixed in `tests/auth/test_reset_password.py` by moving the revocation assertion to immediately after `reset_password`, before the subsequent signin calls that intentionally create new session state.

### Overall Status
- **Build**: Success
- **This Increment's Tests**: Pass (17/17 new: 10 unit + 7 integration)
- **Ready for Operations**: **No, not as a whole unit** — the `auth-api` unit's original SCRUM-16..44 Code Generation (signup/signin/refresh/forgot-password/reset-password/deactivation) is still separately in progress. This increment itself is code-complete and tested, and the full suite is now green.

### Next Steps
- This increment: PRGATE-01 clears cleanly (100%, no override needed) — proceed to PR creation
- Whole unit: resume/complete the original SCRUM-16..44 Code Generation, then run a full-unit Build and Test pass before considering Operations

---

## Feature Increment: Tasks CRUD (added 2026-08-19)

**Scope**: This section covers the **Tasks CRUD** increment only — the first multi-persona/role-differentiated increment in this project (assignee-or-admin authorization). As with prior increments, the `auth-api` unit as a whole remains not yet ready for Operations pending the separately in-progress SCRUM-16..44 work.

### Build Status
- **Build Tool**: `uv` (Python 3.12) — no new dependencies
- **Build Status**: Success — `uv sync` unaffected; `alembic upgrade head` applies the new `task` table (with FK to `user.id`) cleanly
- **Build Artifacts**: None beyond `.venv`

### Test Execution Summary

#### Unit Tests
- **This increment**: 18 tests — `test_task_repository.py` (6), `test_task_service.py` (12)
- **Passed**: 18 / **Failed**: 0
- **Status**: Pass

#### Integration Tests
- **Test Scenarios**: 4 (Scenario 7-10 in `integration-test-instructions.md`) — happy path, validation failures, authorization matrix, unauthenticated access — all covered by `tests/tasks/test_task_router.py` (15 tests)
- **Passed**: 15 / **Failed**: 0
- **Status**: Pass

#### Performance Tests
- **Status**: N/A — inherits the project-wide no-formal-target scope; no index beyond the FK/PK on `Task.assignee_id` was added, per NFR Requirements Q1=B (list volume assumed low, consistent with the rest of this local-dev/demo-scope project)

#### Additional Tests
- **Contract Tests**: N/A — single monolithic service
- **Security Tests**: Not separately exercised beyond PRGATE-03 (to run before merge, if/when this increment is PR'd) — authorization is enforced inside `TaskService` (not bypassable via the router, since it's checked identically whichever way the code path is reached), covered by the authorization-matrix tests above; all 5 routes require `get_current_user` (SECURITY-08), covered by the unauthenticated-access tests
- **E2E Tests**: N/A — no new HTTP surface beyond the 5 new `/tasks` routes, all covered by integration tests above

### Full Suite Result (Whole Repository, as of this increment)
- **Total**: 134 tests
- **Passed**: 134
- **Failed**: 0
- **Pass rate**: 100% — clears the PR Readiness Gate's 80% threshold (PRGATE-01) with no exceptions

**Note (2026-08-19)**: Two pre-existing, unrelated flaky "most-recent-first ordering" tests (one new to this increment, `test_task_repository.py::test_list_paginated_orders_most_recently_created_first`; one carried over from Login Audit Logging, `test_login_audit_repository.py::test_list_recent_orders_most_recent_first`) were discovered via full-suite background runs and fixed during this increment's Code Generation, before this Build and Test stage began — see `aidlc-docs/construction/auth-api/code/tasks-summary.md` for detail. Both were test-determinism fixes only; no application behavior changed.

### Overall Status
- **Build**: Success
- **This Increment's Tests**: Pass (33/33 new: 18 unit + 15 integration)
- **Ready for Operations**: **No, not as a whole unit** — the `auth-api` unit's original SCRUM-16..44 Code Generation (signup/signin/refresh/forgot-password/reset-password/deactivation) is still separately in progress. This increment itself is code-complete and tested, and the full suite is green.

### Next Steps
- This increment: PRGATE-01 clears cleanly (100%, no override needed) — awaiting user decision on PR creation
- Whole unit: resume/complete the original SCRUM-16..44 Code Generation, then run a full-unit Build and Test pass before considering Operations
