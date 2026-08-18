# Independent Security Review — PR #2 (PRGATE-03)

Scope: `git diff origin/feature/birthday-wish-email-build-and-test...origin/feature/login-audit-logging` (Login Audit Logging, signin-scoped: `app/audit/*`, `app/auth/service.py`/`router.py`, `app/main.py`, migration `8ebd01839181`), evaluated against SECURITY-01..15.

## Findings

- **[Medium, SECURITY-03]** `app/audit/service.py:44-50,54-59` — the success and failure log lines interpolate the raw `email` (PII) into the structured log message; drop `email` from the log format (keep `event_type`/`user_id`/`ip_address`, or hash the email) since the DB row already carries it and the project's own PII-in-logs precedent (`security-review-1.md`: "no secrets/PII beyond user id") disallows this.
- **[Low, SECURITY-14]** `app/audit/service.py` / `app/audit/repository.py` — the audit trail has no tamper-evidence (no restricted DB grants, no append-only enforcement) and no alerting is wired for repeated `SIGNIN_FAILURE` events, even though this feature is the exact data source that would enable it; acceptable for local-dev scope but worth a follow-up ticket rather than silent scope-out.

No other findings — the read path (`LoginAuditLogRepository`) uses parameterized SQLModel `select()`/`func.count()` throughout (no raw SQL), `GET /admin/audit/logins` is gated by a router-level `Depends(get_current_admin_user)` (deny-by-default, tested for both 401/403), and the enumeration/timing question below came back clean.

**Enumeration/timing check (explicit ask)**: Both `SIGNIN_FAILURE` branches (unknown email → `user_id=None`, wrong password → `user_id` populated) call `AuditLogService.record()` identically before raising the same `InvalidCredentialsError`, so the write path adds no observable branching or timing asymmetry; `user_id` is never included in the HTTP response (BR-4/BR-26 unchanged) and is only readable via the admin-gated listing endpoint — no new enumeration channel opened.

## SECURITY-# Compliance

Omitted as trivially N/A (no infrastructure/network/HTML surface touched by this diff): SECURITY-02, SECURITY-04, SECURITY-06, SECURITY-07.

| Rule | Status | Rationale |
|---|---|---|
| SECURITY-01 | N/A | reuses the existing Postgres connection/engine config, no new data store defined |
| SECURITY-03 | Non-Compliant | email (PII) logged in plaintext — see finding above |
| SECURITY-05 | Compliant | `limit`/`offset` bounded via `Query(ge=..., le=...)`, `ip_address` is server-derived (not user input), ORM-parameterized queries only |
| SECURITY-08 | Compliant | `/admin/audit/logins` router-level `Depends(get_current_admin_user)`, deny-by-default, tested (401/403) |
| SECURITY-09 | Compliant | no new error paths leak internals; generic `InvalidCredentialsError` unchanged |
| SECURITY-10 | Compliant | no new third-party dependency introduced (confirmed in `tech-stack-decisions.md`) |
| SECURITY-11 | Compliant | audit logic isolated in dedicated `app/audit` package, admin endpoint is authenticated (not public-facing) |
| SECURITY-12 | N/A | no changes to password hashing, session, or MFA mechanics |
| SECURITY-13 | N/A | no deserialization of untrusted data introduced |
| SECURITY-14 | Non-Compliant | no tamper-evidence/alerting on the audit trail — see finding above |
| SECURITY-15 | Compliant | `async with` session cleanup on error, single retry then fail-open only for the *secondary* audit write — the primary signin/logout authorization decision is unaffected either way |

**Verdict**: 2 findings requiring resolution before merge.

## Resolution (2026-08-18)
- **[Medium, SECURITY-03]** Fixed — `app/audit/service.py`'s log lines no longer include `email`; only `event_type`/`user_id`/`ip_address` are logged, matching the project's PII-in-logs precedent.
- **[Low, SECURITY-14]** Accepted as a logged follow-up (not a merge blocker) — tamper-evidence/alerting on the audit trail is out of scope for this project's local-dev/demo scope (NFR-4); revisit if deployment scope changes.

Full suite after fixes: 101/101 passing.
