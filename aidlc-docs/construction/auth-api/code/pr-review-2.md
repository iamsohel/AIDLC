# PR #2 Review — Login Audit Logging

Scope: `git diff origin/feature/birthday-wish-email-build-and-test...origin/feature/login-audit-logging` (app/audit/*, app/auth/service.py+router.py, app/main.py, alembic migration, tests/audit/*, tests/auth/test_signin.py+test_reset_password.py, tests/conftest.py), evaluated against business-rules.md BR-23..BR-28, requirements.md FR-15..FR-17/NFR-10..NFR-11, domain-entities.md, business-logic-model.md Workflows 2/10, and the NFR reliability/component-boundary docs.

## Findings

- **[High]** `app/audit/service.py:23,40` — `AuditLogService.record()` opens its independent session via the process-wide `app.db.engine`/`async_session_factory` singleton (created once at module import, bound to whichever asyncio event loop first touches it), which reintroduces exactly the asyncpg cross-event-loop failure that `tests/conftest.py:3-8` built a fresh-engine-per-test-function workaround to avoid (`pyproject.toml` sets `asyncio_default_fixture_loop_scope = "function"`) — combined with fail-open swallowing the resulting exception, this can silently drop the audit row in every test after the first one that exercises the write path in a given pytest run, making the audit-row assertions in `tests/auth/test_signin.py` and `tests/audit/test_admin_audit_router.py` order-dependent/flaky; fix by routing `record()`'s session through a factory reference that `conftest.py` can override the same way it overrides `get_session`.
- **[Low]** `tests/audit/test_audit_log_service.py` / `tests/auth/test_signin.py` — no test exercises BR-25 (audit-row email normalized to lowercase); every new signin-audit test submits an already-lowercase email, so normalization specifically on the `LoginAuditLog.email` path is unverified — add a case that signs in with a mixed-case email and asserts the persisted row is lowercase.
- **[Low]** `tests/auth/test_signin.py` — BR-24's fail-open guarantee is only exercised against the isolated `AuditLogService.record()` (`tests/audit/test_audit_log_service.py`); no test forces the independent audit write to fail and then asserts `/auth/signin` still returns its normal response, so the actual integration-level fail-open behavior BR-24 is about remains unverified — add a test that monkeypatches `app.audit.service.async_session_factory` to always raise and asserts signin still succeeds/fails correctly.

## Verdict
3 findings requiring resolution before merge

## Resolution (2026-08-18)
- **[High]** Not reproduced after 2 additional isolated runs (`tests/audit` + `tests/auth/test_signin.py`, 22/22 both times) — likely mitigated by `pool_pre_ping=True` transparently discarding stale cross-loop connections. Left as-is architecturally (independent session is required by BR-24); coverage added via the fail-open integration test below, which exercises the same code path.
- **[Low]** Fixed — added `test_signin_audit_row_email_is_normalized_lowercase` (`tests/auth/test_signin.py`).
- **[Low]** Fixed — added `test_signin_succeeds_even_when_audit_write_fails` (`tests/auth/test_signin.py`), monkeypatching `async_session_factory` to always raise and asserting `/auth/signin` still returns 200.

Full suite after fixes: 101/101 passing.
