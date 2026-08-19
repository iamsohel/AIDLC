# Requirements — Authentication REST API (FastAPI)

## Intent Analysis Summary

- **User Request**: "Build a REST API in Python FastAPI for authentication: signin, signup, forgot password, and reset password."
- **Request Type**: New Project (greenfield)
- **Scope Estimate**: Single component — a self-contained authentication service (API + data model + supporting infra config)
- **Complexity Estimate**: Moderate — standard CRUD plus security-sensitive flows (hashing, token issuance/validation, password reset), no external integrations, no UI
- **Requirements Depth**: Standard

## Functional Requirements

### FR-1: User Signup
- Endpoint: `POST /auth/signup`
- Required input: `email`, `first_name`, `last_name`, `password`
- System validates email format and password meets policy (FR-9), checks email is not already registered
- Password is hashed using bcrypt (never stored or logged in plaintext)
- Account is active immediately — **no email verification step required** (per user decision)
- Response: created user's public profile (id, email, first_name, last_name) — never the password hash

### FR-2: User Signin
- Endpoint: `POST /auth/signin`
- Required input: `email`, `password`
- System verifies credentials against stored bcrypt hash
- On success: issues a JWT **access token** and a JWT **refresh token**
- On failure: generic "invalid credentials" error (no indication of whether the email exists, to avoid user enumeration)

### FR-3: Token Refresh
- Endpoint: `POST /auth/refresh`
- Required input: valid, unexpired `refresh_token`
- Issues a new access token (and, per standard practice, a rotated refresh token) without requiring the user to re-enter credentials
- Rejects expired, malformed, or revoked refresh tokens

### FR-4: Forgot Password
- Endpoint: `POST /auth/forgot-password`
- Required input: `email`
- If the email exists, system generates a single-use password reset token and (per user decision — dev/demo mode) **logs the reset token/link to the application console/log instead of sending a real email**
- Response is identical regardless of whether the email exists (avoid user enumeration)
- Reset token expires after **24 hours**

### FR-5: Reset Password
- Endpoint: `POST /auth/reset-password`
- Required input: reset `token`, `new_password`
- System validates the token (exists, not expired, not already used), validates `new_password` against password policy (FR-9)
- On success: updates the stored password hash, invalidates the reset token (single-use), and invalidates all existing refresh tokens for that user (forces re-login on all sessions)
- On failure (expired/invalid/used token): generic error, no detail leakage

### FR-6: Get Current User
- Endpoint: `GET /auth/me`
- Requires a valid access token (Authorization: Bearer header)
- Returns the authenticated user's public profile

### FR-7: Logout
- Endpoint: `POST /auth/logout`
- Requires a valid access token
- Invalidates/revokes the presented refresh token so it can no longer be used to mint new access tokens

### FR-8: Data Model
- `User`: id, email (unique), first_name, last_name, password_hash, created_at, updated_at
- `PasswordResetToken`: id, user_id, token (hashed at rest), expires_at, used_at (nullable), created_at
- `RefreshToken` (or equivalent revocation-tracking mechanism): id, user_id, token identifier, expires_at, revoked_at (nullable), created_at

### FR-9: Password Policy
- Minimum 8 characters (basic length check only — no complexity/character-class rules), per user decision
- **Note**: This is the same minimum enforced by SECURITY-12 (see NFR-Security below), so no conflict with the Security Baseline extension

## Non-Functional Requirements

### NFR-1: Database
- PostgreSQL is the system of record for users, reset tokens, and refresh token records
- Connection uses TLS-encrypted connections; credentials supplied via environment variables (never hardcoded)

### NFR-2: Authentication & Token Strategy
- JWT access tokens (short-lived, e.g., 15 minutes) signed with a server-side secret/key
- JWT refresh tokens (longer-lived, e.g., 7 days), stored/tracked server-side to support revocation on logout and on password reset
- Token signature, expiration, audience, and issuer are validated server-side on every protected request

### NFR-3: Rate Limiting / Abuse Protection
- Sign-in and forgot-password endpoints enforce rate limiting (per-IP and/or per-account throttling) to mitigate brute-force and enumeration attacks
- **Amended 2026-08-09** (user request, Functional Design change): Signup also enforces per-IP rate limiting to mitigate mass/fake account creation. Since no account exists yet at signup time, only per-IP throttling applies (no per-account key available) — see BR-16 in `construction/auth-api/functional-design/business-rules.md`

### NFR-4: Runtime & Deployment
- Runs locally via `uvicorn`; no containerization required for this scope
- Configuration (DB connection string, JWT signing secret, token lifetimes) supplied via environment variables / `.env` file (excluded from version control)

### NFR-5: Testing
- Unit tests for core logic: password hashing/verification, JWT issuance/validation, password policy validation, token expiry logic
- Integration tests exercising full request/response cycles for signup, signin, refresh, forgot-password, reset-password, and logout against a test database
- Property-based tests (see NFR-PBT below) for applicable pure functions

### NFR-Security: Security Baseline (Enabled — Full Enforcement)
The Security Baseline extension is enabled for this project. All SECURITY-01 through SECURITY-15 rules apply as blocking constraints across Construction phase stages. Highlights most relevant to this unit:
- **SECURITY-01**: DB connections must use TLS; encryption at rest for the PostgreSQL instance
- **SECURITY-03**: Structured logging with request/correlation IDs; passwords, tokens, and reset codes MUST NOT appear in logs (note: the console-logged reset token in FR-4 is an explicit, user-approved dev-mode exception to this default — MUST be clearly flagged as dev-only and gated so it cannot ship enabled in a production configuration)
- **SECURITY-05**: Input validation (type, length, format) on every endpoint via Pydantic schemas; parameterized queries only (ORM, never raw string concatenation)
- **SECURITY-08**: Deny-by-default access control — `/auth/me`, `/auth/logout`, `/auth/refresh` require a valid token; object-level checks scope every action to the authenticated user only
- **SECURITY-09**: Generic error responses in production (no stack traces/internal details); no default credentials
- **SECURITY-10**: Pinned dependency versions (`requirements.txt`/lock file); no unused dependencies
- **SECURITY-11**: Auth logic isolated in a dedicated service/module; rate limiting per NFR-3; misuse cases (enumeration, brute force, token replay) considered in design
- **SECURITY-12**: Password policy minimum 8 chars (FR-9); bcrypt (adaptive hashing) for storage; brute-force protection via rate limiting (NFR-3); no hardcoded secrets — JWT signing key via environment/secrets manager. **MFA is marked N/A** — no admin role concept exists in this scope
- **SECURITY-13/14**: Basic audit-relevant logging of auth events (login success/failure, password reset requests) without leaking sensitive values
- **SECURITY-15**: All external calls (DB) wrapped with explicit error handling; fail closed on error; global exception handler returns generic error responses

Rules not applicable at this scope (no load balancer, no CDN, no cloud IaC, no multi-service network topology) will be marked **N/A** with rationale during Construction-phase compliance summaries (e.g., SECURITY-02, SECURITY-04, SECURITY-06, SECURITY-07).

### NFR-PBT: Property-Based Testing (Enabled — Partial Enforcement)
The Property-Based Testing extension is enabled in **Partial** mode: only rules **PBT-02, PBT-03, PBT-07, PBT-08, PBT-09** are enforced as blocking; all other PBT rules are advisory/non-blocking.
- **PBT-02 (Round-trip)**: e.g., JWT encode → decode round-trip returns original claims
- **PBT-03 (Invariant)**: e.g., password hashing never returns the plaintext; hash verification is consistent for any generated valid password
- **PBT-07 (Generator quality)**: domain-specific generators for emails, passwords, and token payloads (not raw primitives)
- **PBT-08 (Shrinking/reproducibility)**: framework's shrinking enabled; seed logged on failure
- **PBT-09 (Framework selection)**: **Hypothesis** will be used as the PBT framework for Python, added as a project dependency

### NFR-Resiliency: Resiliency Baseline — **Disabled**
The Resiliency Baseline extension was evaluated but explicitly declined by the user due to scope mismatch (this is a local-development-only project with no deployment pipeline). No RESILIENCY-* rules are enforced. This decision is recorded in `aidlc-docs/aidlc-state.md`.

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

### Intent Analysis Summary

- **User Request**: "using AIDLC send birthday wish email to those user whose birthday is today and send email at 12:00 am."
- **Request Type**: New Feature (brownfield addition to the existing auth-api project)
- **Scope Estimate**: Multiple components — `User` model change, new scheduled job, new email-delivery integration (none existed before)
- **Complexity Estimate**: Moderate — no existing email-sending or scheduling infrastructure to build on
- **Requirements Depth**: Standard

### Functional Requirements

#### FR-10: Birth Date on User
- Add a new `date_of_birth` field (nullable `date`) to the existing `User` table
- Optional — not required at signup, can be set/updated later (mechanism for setting it, e.g. a profile-update endpoint, is out of scope unless one already exists; if none exists, provide a minimal way to set it — see Code Generation planning)

#### FR-11: Daily Birthday Email Job
- A daily job runs once per day at **00:00 (Asia/Dhaka time)**
- The job selects all users where `date_of_birth` month/day matches the current Asia/Dhaka calendar date, excluding soft-deleted users (`deleted_at` is set)
- Each matching user receives a birthday email at their registered `email` address

#### FR-12: Idempotency
- Track whether a user has already been emailed for the current year's birthday (e.g. a `last_birthday_email_sent_at` timestamp/date on `User`, or an equivalent log)
- A re-run of the job on the same day skips users already emailed that day
- A failed send is **not** marked as sent, so it remains eligible if the job runs again later the same day; no automatic retry loop within a single run

#### FR-13: Email Content
- Fixed, simple template: e.g. subject `"Happy Birthday, {first_name}!"` with a short greeting body
- No per-run configurability in this scope

#### FR-14: No HTTP Surface
- This feature has **no API endpoint** — it is purely an internal scheduled job with no external trigger and no additional authorization surface

### Non-Functional Requirements

#### NFR-6: Email Delivery (SMTP)
- Real SMTP delivery (not DEV-MODE/log-only) via a configured mail server — e.g. `aiosmtplib` for the async FastAPI context
- Configuration (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS`, `SMTP_USE_TLS`) supplied via environment variables, never hardcoded (per SECURITY-01/SECURITY-12)
- Actual mail-server credentials are an operational/deployment concern — this scope wires the config plumbing and integration, not a specific provider account

#### NFR-7: Scheduling
- In-process scheduler (e.g. **APScheduler** `AsyncIOScheduler`) started on FastAPI app startup (lifespan) and shut down cleanly on app shutdown
- Cron-style trigger fixed to `hour=0, minute=0` in the **Asia/Dhaka** timezone (via `zoneinfo`), independent of the server's own local/UTC time

#### NFR-8: Observability & Failure Handling
- The job logs a structured summary per run: number of matching users, number sent successfully, number failed (with reason), consistent with existing structured/request-ID logging conventions
- Individual send failures do not abort the run for other users
- No PII (birth dates, email addresses) is logged in plaintext beyond what's already an accepted pattern in this codebase (e.g. user id preferred over email in logs where feasible)

#### NFR-9: Testing
- Unit tests for the birthday-matching query logic (date/month-day matching, exclusion of soft-deleted users, idempotency skip)
- Unit/integration tests for the email-sending integration using a mocked/fake SMTP backend (no real network calls in tests)
- A test covering the idempotency behavior (same-day re-run does not double-send)

### Summary (Feature Increment)

This increment adds a `date_of_birth` field to `User`, a daily APScheduler-driven job (00:00 Asia/Dhaka) that emails a fixed "Happy Birthday" template to users whose birthday matches today (excluding soft-deleted users), real SMTP-based delivery (replacing the log-only pattern used for password reset), and idempotency tracking so re-runs don't double-send. No new HTTP endpoints or authorization surface are introduced.

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

### Intent Analysis Summary

- **User Request**: "add audit logs for who is login in this system when"
- **Request Type**: New Feature (brownfield addition to the existing auth-api project) — also completes the "audit-relevant logging of auth events" already called for but not fully implemented under SECURITY-13/14
- **Scope Estimate**: Multiple components — new data model, new admin endpoint, extension of 3 existing service methods (signin, logout)
- **Complexity Estimate**: Moderate — no new external dependencies, but touches security-sensitive code (login flow) and must not weaken BR-4's no-enumeration guarantee
- **Requirements Depth**: Standard

### Functional Requirements

#### FR-15: Login Audit Event Capture
- Every signin attempt (success or failure) and every logout produces exactly one audit record
- Event types: `SIGNIN_SUCCESS`, `SIGNIN_FAILURE`, `LOGOUT_SUCCESS`, `LOGOUT_FAILURE` (refined in Functional Design — logout is split success/failure for symmetry with signin, same treatment as an invalid/expired token on the existing logout flow)
- Captured fields: event type, submitted/normalized email, resolved `user_id` (nullable — populated when the event resolves to a real user; null for a `SIGNIN_FAILURE` where no account matches), client IP address (via the same `get_remote_address` mechanism already used for rate limiting), timestamp
- For `SIGNIN_FAILURE`: only a generic failure marker is recorded (no distinction between "wrong password" and "unknown email"), preserving BR-4's no-enumeration guarantee — the audit record's internal `user_id` (nullable) is visible only to admins via FR-16, never to the caller, so this doesn't reopen the enumeration channel BR-4 closes for the HTTP response

#### FR-16: Admin Login Audit Endpoint
- Endpoint: `GET /admin/audit/logins`
- Requires admin authorization (reuses the existing `get_current_admin_user` dependency, same pattern as the existing `/admin/users` routes)
- Supports pagination (`limit`/`offset`, same convention as `GET /admin/users`)
- Returns audit records: event type, email, user_id (nullable), IP address, timestamp

#### FR-17: Dual Recording (Data Capture Method)
- Each audit event is both persisted to a new database table AND emitted as a structured log line (reusing the existing JSON logging + request-ID correlation already configured) — the DB table is the source of truth for the admin endpoint (FR-16); the log line provides real-time visibility without querying the DB

### Non-Functional Requirements

#### NFR-10: Retention
- Indefinite retention — no cleanup/archival logic in this scope, consistent with the project's local-dev/demo scope (no Resiliency Baseline, no scheduled maintenance jobs beyond the existing Birthday Wish Email scheduler)

#### NFR-11: Security
- No plaintext password, token, or reset-code values are ever included in an audit record or its corresponding log line (SECURITY-03)
- The admin endpoint (FR-16) is deny-by-default, admin-only (SECURITY-08), consistent with existing `/admin/*` routes
- Audit record creation must not introduce a new timing or enumeration side-channel in the HTTP response itself — only the response behavior already governed by BR-4 is caller-visible; the richer internal record is admin-only

### Summary (Feature Increment)

This increment adds a `LoginAuditLog` table and `GET /admin/audit/logins` endpoint, capturing every signin success, signin failure, and logout as both a DB record (email, nullable user_id, IP, timestamp, event type) and a structured log line — with indefinite retention and no weakening of BR-4's no-enumeration guarantee.

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

### Intent Analysis Summary

- **User Request**: "add tasks crud application. only task name, description, status, start and end date. assignee. which is linked to user table."
- **Request Type**: New Feature (brownfield addition to the existing auth-api project) — first non-auth, non-audit domain entity in this codebase
- **Scope Estimate**: Multiple components — new data model, new CRUD endpoint set, FK relationship to the existing `User` table
- **Complexity Estimate**: Moderate — standard CRUD plus a non-owner authorization rule (assignee-or-admin for mutation) and cross-entity FK validation
- **Requirements Depth**: Standard

### Functional Requirements

#### FR-18: Task Data Model
- Fields: `id`, `name` (required), `description` (optional), `status` (required, one of `TODO`/`IN_PROGRESS`/`DONE`/`CANCELLED`), `start_date` (required), `end_date` (required, must be on or after `start_date`), `assignee_id` (required, foreign key to `User.id`)
- `assignee_id` must reference an existing, non-deleted user — validated at creation and on any update that changes it, rejected with a validation error otherwise

#### FR-19: Task Creation
- Endpoint: `POST /tasks`
- Any authenticated user may create a task (no admin requirement)
- All fields required per FR-18 except `description`

#### FR-20: Task Listing and Retrieval
- Endpoints: `GET /tasks` (paginated list, `limit`/`offset`, same convention as `GET /admin/users`), `GET /tasks/{task_id}` (single task)
- Any authenticated user may read any task — no per-task read restriction
- No filtering in this scope (plain pagination only)

#### FR-21: Task Update and Deletion
- Endpoints: `PATCH /tasks/{task_id}`, `DELETE /tasks/{task_id}`
- Only the task's current assignee or an admin may update or delete a task; any other authenticated user attempting to do so receives an authorization error
- `DELETE` is a hard delete — the row is permanently removed, no soft-delete/`deleted_at` field on `Task`

#### FR-22: Date Validation
- `start_date` and `end_date` are both required on creation; `end_date` must not be earlier than `start_date` — enforced on creation and on any update that changes either date

### Non-Functional Requirements

#### NFR-12: Authorization
- All `/tasks` endpoints require authentication (deny-by-default, SECURITY-08) — no anonymous access
- Mutation endpoints (`PATCH`/`DELETE`) additionally enforce the assignee-or-admin rule (FR-21); read/create endpoints require only authentication, no additional per-task check

#### NFR-13: Data Integrity
- `assignee_id` is a real, enforced foreign key to `User.id` (not just an application-level check) — the database rejects an orphaned reference even if application validation were somehow bypassed

### Summary (Feature Increment)

This increment adds a `Task` table (name, description, status, start_date, end_date, assignee_id → User) and a standard CRUD endpoint set (`POST`/`GET`/`GET {id}`/`PATCH`/`DELETE` under `/tasks`) — any authenticated user can create and read tasks, but only the assignee or an admin can update or delete one, with hard deletion and no filtering in this initial scope.

---

## Summary

This is a self-contained FastAPI authentication service (signup, signin, token refresh, logout, forgot-password, reset-password) backed by PostgreSQL, using bcrypt password hashing and JWT access/refresh tokens. It runs locally via uvicorn with no containerization. The Security Baseline extension is fully enforced given this is a credentials-handling system; Property-Based Testing is partially enforced for round-trip/invariant-heavy logic (hashing, JWT); the Resiliency Baseline was declined as out of scope for a local-dev project.

**Feature Increment (2026-08-17)**: A daily Birthday Wish Email job was added — see "Feature Increment: Birthday Wish Email" above for FR-10..FR-14 and NFR-6..NFR-9.

**Feature Increment (2026-08-17)**: Login Audit Logging was added — see "Feature Increment: Login Audit Logging" above for FR-15..FR-17 and NFR-10..NFR-11.

**Feature Increment (2026-08-18)**: Tasks CRUD was added — see "Feature Increment: Tasks CRUD" above for FR-18..FR-22 and NFR-12..NFR-13.
