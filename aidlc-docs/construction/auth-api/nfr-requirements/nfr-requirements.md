# NFR Requirements — auth-api

## Security
Full Security Baseline enforcement (SECURITY-01..15) as established in `requirements.md`. Highlights relevant to this unit's implementation (see `tech-stack-decisions.md` for the libraries realizing these):
- TLS-encrypted PostgreSQL connection (SECURITY-01)
- Structured JSON logging with request-correlation IDs; no passwords/tokens/reset codes in logs, except the explicitly flagged dev-mode reset-token console log (SECURITY-03)
- Pydantic-schema input validation on every endpoint; ORM-only queries, no raw SQL (SECURITY-05)
- Deny-by-default access control on `/auth/me`, `/auth/logout`, `/auth/refresh` (SECURITY-08)
- Generic error responses in production; no default credentials (SECURITY-09)
- Pinned dependency versions via `uv.lock` (SECURITY-10)
- Auth logic isolated in the `auth` package; rate limiting per BR-14/BR-16 (SECURITY-11)
- bcrypt via `passlib`, min 8-char password policy, no hardcoded secrets — JWT signing key via environment variable (SECURITY-12)
- Audit-relevant logging of auth events without leaking sensitive values (SECURITY-13/14)
- All DB calls wrapped with explicit error handling; fail closed; global exception handler (SECURITY-15)

## Performance
- No formal throughput/latency targets (local-dev/demo scope, Q8=A)
- Expectation: correctness first; interactive (sub-second) response times under normal local single-user load are sufficient
- Async I/O end-to-end (per Application Design Q5) is used for architectural correctness (non-blocking event loop), not to hit a specific numeric target

## Scalability
N/A — single local process via `uvicorn`, no horizontal scaling, no load balancing, no auto-scaling (NFR-4). Not revisited unless the project's deployment scope changes.

## Availability
N/A — local-dev-only, no uptime SLA, no failover/disaster-recovery requirement (NFR-4, Resiliency Baseline explicitly disabled).

## Reliability
- Fail-closed error handling: any unexpected exception (e.g., DB connection failure) results in a generic 500 response via `GlobalExceptionHandlers`, never a partial/inconsistent state exposed to the client (SECURITY-15)
- Refresh token rotation (BR-7) and reset-token single-use (BR-11) enforcement rely on DB transactional consistency — service methods that mutate multiple rows (e.g., reset-password: update password + mark token used + revoke all refresh tokens) execute within a single DB transaction so partial failure cannot leave inconsistent state

## Maintainability
- Type-annotated Python throughout (SQLModel + Pydantic provide this natively)
- `uv` lock file ensures reproducible installs
- Feature-grouped code organization (per Application Design) keeps all auth logic co-located for a project this size
- Test coverage per NFR-5: unit tests (business rules, utilities), integration tests (full request/response cycles per endpoint), property-based tests via Hypothesis for the PBT-partial-enforced rules (PBT-02, 03, 07, 08, 09 — round-trip/invariant testing of hashing and JWT encode/decode)

## Usability
N/A — this is a backend REST API with no UI; usability is expressed only as clear, consistent JSON error/response shapes (covered under Security's generic-error-response rule and the API contracts in `component-methods.md`)

## Property-Based Testing (Partial Enforcement — carried from requirements.md)
- Framework: Hypothesis (already committed, PBT-09)
- PBT-02 (round-trip): JWT encode → decode returns original claims (via `python-jose`)
- PBT-03 (invariant): password hashing never returns plaintext; `passlib` verify is consistent for any generated valid password
- PBT-07 (generator quality): Hypothesis strategies built for emails, passwords, and token payloads — not raw primitives
- PBT-08 (shrinking/reproducibility): Hypothesis's built-in shrinking enabled by default; failure seeds logged

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

### Security
- SMTP credentials (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS`, `SMTP_USE_TLS`) supplied via environment variables only, never hardcoded (SECURITY-01/12), same pattern as the DB connection string and JWT secret
- No PII (birth dates, full email addresses) logged in the run-summary or failure logs beyond user id (NFR-8, BR-21) — consistent with SECURITY-03
- `date_of_birth` is a self-service-editable field like `first_name`/`last_name`/`email` — no new authorization surface, existing `CurrentUserDependency`-gated `PATCH /users/me` already applies (SECURITY-08)

### Performance
- No formal throughput/latency target for the daily run (inherits the project-wide N/A — local-dev/demo scope); correctness (every eligible user emailed exactly once per year) matters more than run duration at this scale
- Emails are sent sequentially per matched user within a single run (per Workflow 9) — acceptable given local-dev scope; not designed for high user-count batch throughput

### Scalability
N/A — inherits the project-wide decision (single local process, no horizontal scaling). Not revisited unless the project's deployment scope changes.

### Availability
- **SMTP is a hard startup dependency** (Clarification Q1=B): if SMTP configuration is incomplete, the FastAPI app fails to start entirely — this is a deliberate fail-fast choice so a misconfigured environment is caught immediately rather than silently degrading the birthday-email feature while everything else appears to work
- If SMTP is configured but the mail server is unreachable at run time, that's a per-user send failure (BR-21) — the app itself keeps running; only that day's affected sends are skipped and become eligible again next run

### Reliability
- Per-user failure isolation (BR-21): one user's SMTP failure never aborts the run or affects other users
- Idempotency (BR-20) is DB-transaction-safe: `mark_birthday_email_sent` is committed immediately after each successful send (not batched at the end), so a mid-run crash only re-processes users not yet marked sent, never double-sends already-marked ones
- The scheduler (`APScheduler AsyncIOScheduler`) runs in-process; if the app restarts near midnight and misses the exact trigger, the next scheduler start still has the job registered for the following day's `hour=0, minute=0` trigger — a missed exact-midnight fire is not separately compensated for in this scope (no catch-up/backfill logic)

### Maintainability
- `EmailSender` is a reusable, general-purpose component (Application Design Q3=A) — future features needing email delivery (e.g. upgrading password-reset from DEV-MODE logging) can depend on it directly
- Test coverage per Requirements NFR-9: unit tests for birthday-matching/exclusion/idempotency logic (BR-18..BR-20, including the leap-day case), and email-sending tests using a mocked/fake SMTP backend (no real network calls in the test suite)

### Usability
N/A — no UI; the only user-visible surface is the email content itself (BR-22) and the (already-existing-pattern) `date_of_birth` field in the `PATCH /users/me` / `GET /users/me` JSON contracts

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

### Security
- `ip_address` is resolved from the direct TCP connection only (`request.client.host`) — `X-Forwarded-For` is not trusted, consistent with NFR-4's no-reverse-proxy deployment scope (Q2=A); revisit only if a proxy is ever introduced
- No plaintext password, token, or reset-code value is ever included in a `LoginAuditLog` row or its corresponding log line (SECURITY-03, NFR-11)
- `GET /admin/audit/logins` is deny-by-default, admin-only via the existing `get_current_admin_user` dependency (SECURITY-08), same pattern as `/admin/users`

### Performance
N/A — inherits the project-wide local-dev/demo scope; one additional DB write and one additional log line per signin/logout is not a formal performance target in this scope

### Scalability
N/A — inherits the project-wide decision (single local process, no horizontal scaling)

### Availability
N/A — inherits the project-wide decision; the audit subsystem is explicitly designed to never affect the availability of the signin/logout flows it observes (see Reliability, fail-open)

### Reliability
- **Fail-open, transactionally isolated** (Q1=A): `AuditLogService.record` writes via its own independent DB session/transaction, separate from the primary signin/logout action's session — an audit write failure cannot roll back or block the `RefreshToken` insert/update (or any other primary-action state change) it accompanies, directly realizing BR-24
- An audit write failure is caught within that independent session and logged separately (distinct from the FR-17 success log line), never re-raised into the primary auth flow

### Maintainability
- No new third-party dependency — `LoginAuditLogRepository` reuses the existing async SQLAlchemy session pattern (`db.py`); `AuditLogService`'s structured log line reuses the existing JSON logging module (`app/logging_config.py`) and `request_id_var` correlation, consistent with every other component in the project
- **No additional index beyond the primary key** (Q3=B) — local-dev/demo scale (NFR-4) means `occurred_at`-ordered pagination scans are acceptable without one; revisit if this project's deployment scope ever changes
- Test coverage: unit tests for `AuditLogService.record` (event-type/user_id population per BR-26, fail-open behavior per BR-24), integration tests for `GET /admin/audit/logins` (pagination, admin-only access) and for the extended signin/logout flows (audit row + log line asserted per outcome)

### Usability
N/A — no UI; the only user-visible surface is the admin-only JSON response shape of `GET /admin/audit/logins`

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

### Security
- All `/tasks` endpoints require authentication (`get_current_user`, deny-by-default, SECURITY-08, NFR-12) — no anonymous access
- `PATCH`/`DELETE /tasks/{task_id}` additionally enforce the assignee-or-admin rule (BR-32) inside `TaskService`, not at the router level
- No rate limiting on `POST /tasks` (Q2=A) — task creation requires authentication, unlike anonymous `/auth/signup`, so BR-16's bot-abuse rationale doesn't apply here
- `assignee_id` is a real, database-enforced foreign key to `User.id` (NFR-13) — not just an application-level check

### Performance
- No formal throughput/latency target (inherits the project-wide N/A local-dev/demo scope)
- No index on `assignee_id` (Q1=B) — a full-table scan is acceptable at this project's scale; revisit if the project's deployment scope ever changes or FR-20's filtering scope is later expanded

### Scalability
N/A — inherits the project-wide decision (single local process, no horizontal scaling)

### Availability
N/A — inherits the project-wide decision; no new startup dependency is introduced

### Reliability
- `create`/`update`'s assignee/date validation happens before any DB write — an invalid request never leaves partial state
- No cross-row transactional concern exists for this feature (each operation touches at most one `Task` row plus a read-only `User` lookup)

### Maintainability
- No new third-party dependency — `TaskRepository`/`TaskService`/`TaskRouter` reuse the existing async SQLAlchemy session pattern, `get_current_user` dependency, and Pydantic validation conventions
- Test coverage: unit tests for `TaskService` (assignee/date validation, assignee-or-admin authorization matrix), integration tests for all 5 endpoints (happy path + each documented failure mode per `business-logic-model.md` Workflows 11-15)

### Usability
N/A — no UI; the only user-visible surface is the JSON request/response shapes of the 5 `/tasks` endpoints
