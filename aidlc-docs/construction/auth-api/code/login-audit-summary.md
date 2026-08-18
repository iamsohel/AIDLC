# Code Generation Summary — Login Audit Logging

**Traceability**: FR-15..FR-17, NFR-10..NFR-11 (`requirements.md`), BR-23..BR-28 (`business-rules.md`), Workflow 2 extended (`business-logic-model.md`). Plan: `aidlc-docs/construction/plans/auth-api-code-generation-plan-login-audit.md`. Jira: Epic [SCRUM-58](https://devsohel11.atlassian.net/browse/SCRUM-58), Tasks SCRUM-59..SCRUM-69.

## Scope

**Signin only.** `AuthService.logout` / `POST /auth/logout` (FR-7) does not exist yet in this codebase — it remains outstanding under the separate, still-in-progress SCRUM-16..44 auth-api Code Generation work. Login Audit Logging's Functional/NFR Design assumed logout already existed; per explicit user decision, `LOGOUT_SUCCESS`/`LOGOUT_FAILURE` audit wiring (Workflow 7 extended) is **deferred** until FR-7 itself is built. `LoginAuditEventType` already defines all 4 values (schema is forward-compatible); only the two signin values are ever emitted by this increment's code, and `GET /admin/audit/logins` will show zero `LOGOUT_*` rows until that follow-up lands.

## Files Created

- `app/audit/__init__.py`
- `app/audit/models.py` — `LoginAuditEventType` enum, `LoginAuditLog` SQLModel
- `app/audit/repository.py` — `LoginAuditLogRepository` (`create`, `list_recent`, `count`)
- `app/audit/service.py` — `AuditLogService` (`record` — independent-session, awaited-inline, single-retry, fail-open write per BR-24/NFR Design Q1=A/Q2=A; `list_events`)
- `app/audit/schemas.py` — `LoginAuditLogView`, `LoginAuditLogListResponse`
- `app/audit/router.py` — `GET /admin/audit/logins`
- `alembic/versions/8ebd01839181_add_login_audit_log_table.py` — creates `loginauditlog`, no index beyond the primary key (NFR Requirements Q3=B)
- `tests/audit/__init__.py`, `tests/audit/test_login_audit_repository.py` (5 tests), `tests/audit/test_audit_log_service.py` (5 tests), `tests/audit/test_admin_audit_router.py` (4 tests)

## Files Modified

- `app/auth/service.py` — `AuthService.signin` gains `ip_address: str`; records `SIGNIN_FAILURE` (unknown email → `user_id=None`; wrong password or deactivated account → `user_id` populated, BR-26) before raising, and `SIGNIN_SUCCESS` after committing the new `RefreshToken`
- `app/auth/router.py` — `signin` handler extracts `ip_address` via the existing `get_remote_address` (already used for rate limiting) and passes it through
- `app/main.py` — registers the new admin audit router
- `alembic/env.py` — imports `app.audit.models` so Alembic autogenerate sees `LoginAuditLog`
- `tests/conftest.py` — imports `app.audit.models` so the test DB's `metadata.create_all` creates `loginauditlog`
- `tests/auth/test_signin.py` — 2 existing unit tests updated for the new `ip_address` parameter; 3 new integration tests asserting audit rows (success, unknown-email failure, wrong-password failure)
- `tests/auth/test_reset_password.py` — 6 existing `service.signin(...)` calls updated for the new `ip_address` parameter

## Test Results

Full suite: **98/99 passing**. The 1 failure (`test_reset_password_success_updates_password_and_revokes_all_sessions`) is the same pre-existing, unrelated failure already flagged in the Birthday Wish Email increment's Build and Test — it belongs to the separately in-progress SCRUM-37 work (`revoke_all_for_user` not reflected in-session) and was not touched by this increment.

## Out of Scope

- `LOGOUT_SUCCESS`/`LOGOUT_FAILURE` audit wiring (deferred, see Scope above)
- Filtering on `GET /admin/audit/logins` (BR-27 — plain pagination only)
- Any index on `LoginAuditLog` beyond the primary key (NFR Requirements Q3=B)
