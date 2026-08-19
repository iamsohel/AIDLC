# NFR Design Patterns — auth-api

## Resilience Patterns
- **DB connection pooling**: Explicit pool configuration on the async SQLAlchemy/SQLModel engine — `pool_size=5`, `pool_pre_ping=True` (Q1=B). `pool_pre_ping` issues a lightweight liveness check before handing out a pooled connection, so a stale/dropped local Postgres connection is detected and transparently replaced rather than surfacing as a request failure.
- **Fail-closed error handling**: Carried from `nfr-requirements.md` — any unhandled exception (including DB errors) is caught by `GlobalExceptionHandlers` and returns a generic 500; no partial state is exposed to the client (SECURITY-15)
- **Transactional multi-row mutations**: Reset-password (update password + mark token used + revoke all refresh tokens) executes within a single DB transaction — carried from `nfr-requirements.md` Reliability section
- **Broader resiliency (retries, circuit breakers, bulkheads)**: Explicitly **not** applied — Resiliency Baseline extension disabled (local-dev-only scope, no flaky remote dependencies)

## Scalability Patterns
N/A — single local process (NFR-4). No pattern applied.

## Performance Patterns
- Async I/O end-to-end (already established in Application Design) is the sole performance-relevant pattern; no caching layer, no query optimization patterns beyond standard indexed lookups (email, token hashes, token identifiers — see `logical-components.md` for index list)
- No formal latency/throughput targets to design against (Q8=A, NFR Requirements)

## Security Patterns
- **Request correlation**: Middleware generates a UUID per incoming request, reusing an incoming `X-Request-ID` header if the client supplies one; the ID is bound into the logging context (e.g., via a `contextvars`-backed logging filter) so every log line for that request carries it (Q4=A, SECURITY-03)
- **Migration execution**: Alembic migrations are run manually via `alembic upgrade head` as a documented setup step, never automatically by the running app — keeps schema changes deliberate and auditable, avoids a race where multiple app instances (even though only one is expected here) might attempt concurrent auto-migration (Q3=A)
- **Secret management**: Single static `JWT_SECRET` from an environment variable, no rotation support (Q5=A) — appropriate for local-dev scope; if this project ever moves to a shared/production environment, secret rotation would need to be revisited at that time (documented as a known scope boundary, not implemented speculatively)
- **Generic errors, deny-by-default auth, input validation, pinned dependencies**: Carried unchanged from `nfr-requirements.md` — no new pattern needed beyond what's already specified there and in `business-rules.md`

## Logical Components
No health-check endpoint added (Q2=B) — strictly the 7 endpoints from `requirements.md`. See `logical-components.md` for the full list of concrete components this NFR design introduces beyond Application Design's component set (middleware, engine configuration, logging setup).

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

## Resilience Patterns (additions)
- **Misfire catch-up**: `APScheduler`'s `misfire_grace_time` is configured (Q1=A) so that if the app is down/restarting at exactly 00:00 Asia/Dhaka, the run still fires as soon as the app is back up, as long as it's still the same calendar day. If the app is down for the entire day, that day's run is skipped (grace window exceeded) — no cross-day backfill.
- **SMTP connection reuse with reconnect-on-failure**: `EmailSender` opens one SMTP connection per `BirthdayEmailJob.run()` and reuses it across all sends in that run (Q4=A). If a send fails due to a dropped/stale connection, `EmailSender` attempts one reconnect before the next user's send — this preserves BR-21's per-user failure isolation (one user's failure, even a connection-level one, doesn't abort the run for the remaining users)
- **Fail-fast startup carried from NFR Requirements**: the app refuses to start if SMTP config is incomplete (Clarification Q1=B) — this is a startup-time resilience decision, not a runtime one

## Performance Patterns (additions)
- No index added on `date_of_birth` (Q2=B) — a full scan of the `user` table for month/day matching is acceptable at this project's local-dev/demo scale, consistent with the existing "correctness first, no formal throughput target" stance carried from `nfr-requirements.md`
- Sequential (not concurrent) sends within a run — matches the single-reused-SMTP-connection pattern above and keeps the implementation simple; acceptable given no throughput target exists

## Security Patterns (additions)
- **Job-run correlation ID**: `BirthdayEmailJob.run()` generates a `job_run_id` (UUID4) once per invocation, bound into a `contextvars`-backed logging filter the same way the existing Request-ID Middleware works for HTTP requests (Q3=A) — every log line for that run (matched count, each per-user outcome, the final summary) carries the same `job_run_id`, making a single run's logs easy to isolate even though the job has no HTTP request to anchor a correlation ID to
- SMTP credential handling, PII-minimization in logs, and the self-service `date_of_birth` authorization surface: carried unchanged from `nfr-requirements.md`

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

## Resilience Patterns (additions)
- **Independent-session write, awaited inline** (NFR Requirements Q1=A, NFR Design Q1=A): `AuditLogService.record` opens its own DB session/transaction — separate from the primary signin/logout action's session — and the caller `await`s it before the HTTP response is returned. This guarantees the audit row exists by the time the caller sees a response, while the separate session/transaction boundary still guarantees a write failure there cannot roll back or block the primary action's own state changes (BR-24). The small added latency of one extra `INSERT` was accepted over the durability gap a fire-and-forget task would introduce (Q1=A over Q1=B).
- **Single retry on audit write failure**: mirrors `EmailSender`'s single-reconnect-attempt pattern from the Birthday Wish Email increment — if the independent-session write raises, `AuditLogService.record` attempts exactly one immediate retry (fresh session) before giving up, logging the failure separately, and returning control to the caller without raising (Q2=A). No retry loop/backoff beyond this single attempt — consistent with the Resiliency Baseline extension being disabled project-wide.

## Performance Patterns (additions)
- No new index (carried from `nfr-requirements.md` Q3=B) — the admin listing's `occurred_at`-ordered pagination relies on a full-table scan/sort at this project's local-dev/demo scale
- One additional synchronous DB write (audit) and one additional structured log line per signin/logout call — no formal latency target exists to design against (inherits project-wide N/A performance scope)

## Security Patterns (additions)
- **Audit log line reuses the existing request correlation ID**: because `AuditLogService.record` is called from inside the same request-handling code path as the signin/logout HTTP endpoints, the structured log line it emits automatically picks up the already-bound per-request `request_id` via the existing `contextvars`-backed logging filter (`config.py`) — no new correlation mechanism was needed here, unlike the Birthday job (which has no HTTP request to anchor to and needed its own `job_run_id`)
- IP resolution (direct connection only, no `X-Forwarded-For` trust), no-plaintext-secrets-in-logs, and admin-only endpoint access: carried unchanged from `nfr-requirements.md`

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

## Reliability / Validation Patterns (additions)
- **Single validation home for date-range checks**: `end_date >= start_date` (BR-29) is validated inside `TaskService`, not as a Pydantic field/model validator on the request schemas. This is a deliberate departure from the `User.date_of_birth` precedent (a stateless Pydantic `field_validator`, since it only ever compares against "today") — a partial `PATCH` can supply just one of `start_date`/`end_date`, so only the service (which fetches the existing task first and merges) can validate the resulting pair correctly. `TaskService.create` uses the same check for consistency, even though both dates are always present there.
- **Single validation home for assignee checks**: `assignee_id` existence/non-deleted validation (BR-30) is likewise service-layer-only (it requires a `UserRepository` lookup, which Pydantic validators cannot perform) — used identically by `create` and by `update` when `assignee_id` is present.
- **Not-found before authorization**: `TaskService.update`/`delete` check task existence before the assignee-or-admin authorization check (BR-32) — a request for a task that doesn't exist always returns not-found, never an authorization error, regardless of caller identity.

## Security Patterns (additions)
- **Exception → HTTP status mapping**: this codebase keeps a single shared exception module (`app/auth/exceptions.py`, all deriving from `AuthError`) rather than one per package — confirmed by `app/users/`'s own exceptions (`UserNotFoundError`, `EmailAlreadyInUseError`, `UserAlreadyDeactivatedError`) already living there. Tasks CRUD follows the same convention rather than introducing a new per-package exception module: `TaskNotFoundError` (new) → 404, the **existing** `ForbiddenError` (reused as-is, not a new type) → 403 for the assignee-or-admin failure, `InvalidAssigneeError`/`InvalidDateRangeError` (new) → 422. All registered in the existing `_STATUS_BY_EXCEPTION`/`_GENERIC_MESSAGE_BY_EXCEPTION` dicts in `exception_handlers.py` — no new exception handler function needed, since `AuthError` is already the catch-all registered against `handle_auth_exception` (SECURITY-09: no internal details leaked beyond the specific failure category)
- Deny-by-default authentication (`get_current_user` on every route) and the in-service assignee-or-admin check: carried unchanged from `nfr-requirements.md`
