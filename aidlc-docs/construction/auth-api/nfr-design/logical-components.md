# Logical Components — auth-api (NFR Design)

These are cross-cutting infrastructure components introduced to satisfy NFR requirements, supplementing the business components already defined in Application Design (`components.md`).

## 1. DB Engine Configuration
**Purpose**: Async SQLAlchemy/SQLModel engine with tuned connection pool.
**Configuration**: `pool_size=5`, `pool_pre_ping=True`, connection string from `DATABASE_URL` env var (TLS-enforced per SECURITY-01)
**Location**: `db.py`

## 2. Request-ID Middleware
**Purpose**: Generates/propagates a per-request correlation ID for structured logging (SECURITY-03).
**Behavior**: On each incoming request, reuse `X-Request-ID` header if present, else generate a UUID4; store in a `contextvars.ContextVar`; include in the response headers; every log statement during that request's lifecycle picks it up via a logging filter.
**Location**: `main.py` (registered as ASGI middleware)

## 3. Logging Configuration
**Purpose**: Structured JSON logging satisfying SECURITY-03.
**Behavior**: Configures Python's `logging` module with a JSON formatter (fields: timestamp, level, logger name, message, request_id) and a filter that injects the current request ID from the Request-ID Middleware's context var. Explicitly excludes password/token/reset-code values from any log call (enforced by code review discipline + the dev-mode-only, clearly-flagged exception for the forgot-password console log per FR-4/SECURITY-03).
**Location**: `config.py` (logging setup) / used throughout `auth/`

## 4. Database Indexes
**Purpose**: Support the lookup patterns in `business-logic-model.md` without full table scans.
| Table | Index | Supports |
|---|---|---|
| `user` | Unique index on `email` (normalized/lowercased) | Signup uniqueness check, signin/forgot-password lookup (BR-1, BR-4) |
| `passwordresettoken` | Index on `token_hash` | Reset-password lookup (BR-11) |
| `refreshtoken` | Unique index on `token_identifier` | Refresh/logout lookup (BR-7, BR-8, BR-13) |
| `refreshtoken` | Index on `user_id` | Bulk revocation on password reset (BR-11) |

## 5. Alembic Migration Setup
**Purpose**: Schema versioning, run manually (Q3=A).
**Behavior**: `alembic/` directory with `env.py` configured against the SQLModel metadata; developer runs `alembic revision --autogenerate` + `alembic upgrade head` as documented setup steps (covered in Build and Test instructions).
**Location**: `alembic/` (project root, alongside `app/`)

## 6. Environment / Settings Loader
**Purpose**: Centralize env-var-driven configuration (DB URL, `JWT_SECRET`, token lifetimes, rate-limit thresholds) via `python-dotenv` + a typed settings object.
**Location**: `config.py`

## Explicitly Not Introduced
- No health-check endpoint (Q2=B)
- No cache layer (no NFR justifies one)
- ~~No message queue / background job runner (no async-processing requirement exists)~~ — **superseded by the Birthday Wish Email increment (2026-08-17)**, which introduces an in-process scheduler; see below. Still no message queue (no cross-process/distributed need).
- No circuit breaker / retry library (Resiliency Baseline disabled) — the Birthday Wish Email increment's reconnect-on-failure (below) is a narrow, feature-local exception, not a general retry framework

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

## 7. BirthdayScheduler Configuration
**Purpose**: In-process `APScheduler` `AsyncIOScheduler` instance, the codebase's first background job runner.
**Configuration**: Cron trigger `hour=0, minute=0`, timezone `Asia/Dhaka` (via stdlib `zoneinfo`); `misfire_grace_time` set so a missed exact-midnight fire still runs later the same calendar day (Q1=A), but not across a day boundary.
**Location**: `app/auth/scheduler.py`, started/stopped via a new `lifespan` context manager in `main.py`

## 8. EmailSender SMTP Client Configuration
**Purpose**: `aiosmtplib`-based client, connection-per-run (Q4=A).
**Configuration**: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS`, `SMTP_USE_TLS` from env vars, validated at app startup (fail-fast, NFR Requirements Clarification Q1=B); one connection opened at the start of `BirthdayEmailJob.run()`, reused per send, with a single reconnect attempt on a mid-run connection failure
**Location**: `app/auth/email_sender.py`

## 9. Job-Run Correlation Logging
**Purpose**: `job_run_id` (UUID4) generated once per `BirthdayEmailJob.run()` invocation, bound into the logging context for the duration of that run (Q3=A) — the scheduler-triggered equivalent of the existing Request-ID Middleware pattern.
**Location**: `app/auth/birthday_job.py`, reusing the logging-filter mechanism already configured in `config.py`

## 10. Database Index Decision (no new index)
Per Q2=B, no index is added on `date_of_birth` — the birthday-matching query relies on a full scan of the `user` table, consistent with this project's local-dev/demo scale and its existing no-formal-throughput-target stance.

## Explicitly Not Introduced (increment-specific)
- No index on `date_of_birth` (Q2=B)
- No cross-run/cross-day backfill for missed scheduler fires (Q1=A covers only same-day catch-up)
- No general-purpose retry/circuit-breaker library — only the narrow, single-reconnect-attempt behavior in `EmailSender`

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

## 11. AuditLogService Independent Session
**Purpose**: Isolates every `LoginAuditLog` write from the primary signin/logout DB session/transaction, so an audit write failure can never roll back or block the primary auth action (BR-24, NFR Requirements Q1=A).
**Configuration**: `AuditLogService.record` opens its own async SQLAlchemy session (same engine/pool as `db.py`, but a distinct session instance from the one injected into `AuthService` for the request), performs the `LoginAuditLogRepository.create` insert + commit, and is `await`ed inline by the caller before the HTTP response returns (NFR Design Q1=A). On failure, one immediate retry is attempted with a fresh session before giving up and logging the failure separately (NFR Design Q2=A) — the exception is never re-raised into the primary auth flow.
**Location**: `app/audit/service.py`

## 12. LoginAuditLogRepository
**Purpose**: Data access for `LoginAuditLog` — `create`, `list_recent`, `count` (see `component-methods.md`).
**Configuration**: Standard async SQLAlchemy/SQLModel repository, same shape as `UserRepository`; no new index beyond the primary key (carried from NFR Requirements Q3=B).
**Location**: `app/audit/repository.py`

## 13. Audit Log Line Correlation (no new component)
**Purpose**: Structured log line for FR-17's dual recording.
**Behavior**: Emitted from inside `AuthService.signin`/`logout`'s existing request-handling code path, so it automatically inherits the current request's `request_id` via the Request-ID Middleware's existing `contextvars` logging filter — no new correlation-ID component was needed (unlike the Birthday job's `job_run_id`, item 9 above, which has no HTTP request to anchor to).
**Location**: `app/audit/service.py`, reusing `app/logging_config.py`

## Explicitly Not Introduced (increment-specific)
- No new index on `LoginAuditLog` beyond the primary key (NFR Requirements Q3=B)
- No fire-and-forget/background-task execution for the audit write (NFR Design Q1=A chose awaited-inline instead)
- No retry loop/backoff beyond the single retry attempt in item 11 (Resiliency Baseline disabled project-wide)

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

## 14. Task Domain Exceptions (extends existing module, no new component)
**Purpose**: `TaskNotFoundError`, `InvalidAssigneeError`, `InvalidDateRangeError` — new exception classes added to the existing shared `app/auth/exceptions.py` module (all deriving from `AuthError`), following this codebase's established single-exception-module convention rather than introducing a new per-package module. The existing `ForbiddenError` is reused as-is for the assignee-or-admin authorization failure — no new type needed.
**Configuration**: Registered in the existing `_STATUS_BY_EXCEPTION`/`_GENERIC_MESSAGE_BY_EXCEPTION` dicts in `app/auth/exception_handlers.py`: `TaskNotFoundError` → 404, `InvalidAssigneeError`/`InvalidDateRangeError` → 422. `ForbiddenError` → 403 mapping already exists.
**Location**: `app/auth/exceptions.py`, `app/auth/exception_handlers.py`

## 15. Task Database Index Decision (no new index)
Per NFR Requirements Q1=B, no index is added on `assignee_id` beyond the foreign-key constraint itself (Postgres does not auto-index the referencing side of a FK) — a full scan of the `task` table for assignee-based lookups is acceptable at this project's local-dev/demo scale.

## Explicitly Not Introduced (increment-specific)
- No index on `assignee_id` (NFR Requirements Q1=B)
- No rate limiting on any `/tasks` endpoint (NFR Requirements Q2=A)
- No new exception-handling mechanism — reuses the existing `AuthError`/`handle_auth_exception` machinery
