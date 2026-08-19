# Components — Authentication REST API

**Organization style** (per Q1=B): Feature/domain-grouped. All components below live under a single `auth` feature package rather than being split into top-level `routers/`, `services/`, `repositories/` directories. See `application-design.md` for the full directory layout.

---

## 1. AuthRouter
**Purpose**: HTTP API layer. Declares the 7 authentication endpoints, performs request/response marshalling via Pydantic schemas, and delegates all business logic to `AuthService`.

**Responsibilities**:
- Define routes: `POST /auth/signup`, `POST /auth/signin`, `POST /auth/refresh`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `GET /auth/me`, `POST /auth/logout`
- Apply rate limiting to `/auth/signin` and `/auth/forgot-password` via the `RateLimiter` dependency (Q4=A)
- Apply the `CurrentUserDependency` to protected routes (`/auth/me`, `/auth/logout`)
- Translate `AuthService` return values into HTTP responses (status codes, response schemas)
- Contains **no** business logic itself — thin orchestration only

**Interface**: FastAPI `APIRouter` instance, mounted in `main.py`

---

## 2. AuthService
**Purpose**: Single orchestration component for all authentication business logic (per Q2=A). Handles signup, signin, refresh, logout, get-current-user, forgot-password, and reset-password directly — it does not delegate to sub-services, but does call shared utility modules (`PasswordUtils`, `JWTUtils`) and repositories.

**Responsibilities**:
- Enforce business rules: email uniqueness, password policy (FR-9), generic/no-enumeration error behavior (FR-2, FR-4), single-use reset tokens (FR-5), refresh token rotation and revocation (FR-3, FR-5, FR-7)
- Coordinate calls to `UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository`
- Call `PasswordUtils` for hashing/verification and `JWTUtils` for token issuance/validation/rotation
- Raise domain exceptions (see `AuthExceptions`) on failure conditions; never leak internal details

**Interface**: Plain Python class, instantiated per-request via FastAPI dependency injection (constructor takes repositories + config)

---

## 3. UserRepository
**Purpose**: Data access for the `User` entity.

**Responsibilities**:
- CRUD-style access to `User` rows (create, get-by-email, get-by-id, update password hash)
- No business logic — pure data access (per Q3=A repository pattern)

**Interface**: Plain Python class wrapping an async SQLAlchemy session

---

## 4. PasswordResetTokenRepository
**Purpose**: Data access for the `PasswordResetToken` entity.

**Responsibilities**:
- Create reset tokens, look up by token value, mark as used, check expiry state at the data level (query support; expiry/used business rules enforced in `AuthService`)

**Interface**: Plain Python class wrapping an async SQLAlchemy session

---

## 5. RefreshTokenRepository
**Purpose**: Data access for the `RefreshToken` (revocation-tracking) entity.

**Responsibilities**:
- Create refresh token records, look up by token identifier, revoke a single token, revoke all tokens for a user (used on password reset), check revocation/expiry state at the data level

**Interface**: Plain Python class wrapping an async SQLAlchemy session

---

## 6. PasswordUtils
**Purpose**: Utility module (not a service class, per Q2=A) for password hashing and verification using bcrypt.

**Responsibilities**:
- Hash a plaintext password
- Verify a plaintext password against a stored hash
- Since `bcrypt` is synchronous/CPU-bound, both operations are offloaded to a threadpool (`asyncio.to_thread`) per Q5, so they don't block the event loop

**Interface**: Module-level async functions

---

## 7. JWTUtils
**Purpose**: Utility module (not a service class, per Q2=A) for JWT access/refresh token issuance and validation.

**Responsibilities**:
- Issue signed access tokens (short-lived) and refresh tokens (longer-lived) with standard claims (sub, exp, iat, jti)
- Decode and validate token signature/expiry/claims
- Support the rotation pattern used by `/auth/refresh` (issue new refresh token, caller is responsible for revoking the old one via `RefreshTokenRepository`)

**Interface**: Module-level functions (mostly CPU-light; not required to run in threadpool, but any measurably blocking calls follow the general Q5 threadpool-offload pattern)

---

## 8. CurrentUserDependency
**Purpose**: FastAPI dependency that extracts and validates the bearer access token on protected routes, resolving it to the authenticated `User`.

**Responsibilities**:
- Extract `Authorization: Bearer` header
- Validate token via `JWTUtils`
- Load the user via `UserRepository`
- Raise an authentication exception (401) on missing/expired/invalid token — no profile data leaked (FR-6)

**Interface**: FastAPI `Depends()`-compatible callable

---

## 9. RateLimiter
**Purpose**: Cross-cutting component enforcing NFR-3 rate limiting on `/auth/signin`, `/auth/forgot-password`, and `/auth/signup` (signup coverage added 2026-08-09 per user request — see BR-16).

**Responsibilities**:
- Apply per-IP and/or per-account throttling declaratively via FastAPI middleware/dependency (Q4=A)
- Signin/forgot-password: both per-IP and per-account limits (BR-14); signup: per-IP only, no account exists yet (BR-16)
- Reject requests exceeding the configured threshold with a generic throttling response

**Interface**: Library-backed dependency/middleware (e.g., `slowapi`), configured centrally and attached to specific routes in `AuthRouter`

---

## 10. AuthExceptions
**Purpose**: Domain exception types raised by `AuthService` (e.g., `InvalidCredentialsError`, `EmailAlreadyRegisteredError`, `InvalidOrExpiredTokenError`, `InvalidOrExpiredResetTokenError`).

**Responsibilities**:
- Represent business-rule failures without HTTP concerns
- Consumed by `GlobalExceptionHandlers` to produce generic, non-leaking HTTP error responses (SECURITY-09)

**Interface**: Python exception classes

---

## 11. GlobalExceptionHandlers
**Purpose**: Cross-cutting component translating `AuthExceptions` (and unexpected errors) into HTTP responses.

**Responsibilities**:
- Map each domain exception to the correct HTTP status/response body
- Ensure no stack traces or internal details leak in production responses (SECURITY-09, SECURITY-15)
- Fail closed on unexpected errors (generic 500 response)

**Interface**: FastAPI exception handler functions, registered in `main.py`

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

Per application-design-plan-birthday-email.md: Q1=B (new components live inside the existing `app/auth` package, not a new top-level package), Q2=A (`date_of_birth` settable via the existing self-service profile update path), Q3=A (general-purpose email sender), Q4=A (single-orchestrator job, mirroring `AuthService`).

### 12. EmailSender
**Purpose**: General-purpose utility for sending transactional email over SMTP. Not birthday-specific (per Q3=A) — any future feature (e.g. upgrading the DEV-MODE password-reset logging to a real email) can reuse it without redesign.

**Responsibilities**:
- Send an email given recipient address, subject, and body over SMTP, using configured credentials (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS`, `SMTP_USE_TLS`) supplied via `app/config.py` (env vars, never hardcoded — SECURITY-01/12)
- Raise a typed delivery-failure exception so callers can log/handle per-recipient failures without crashing a batch run
- Async interface (tech stack for the underlying SMTP client, e.g. `aiosmtplib`, finalized in NFR Requirements)

**Interface**: Plain Python class, instantiated with SMTP config; async `send(to: str, subject: str, body: str) -> None` method

---

### 13. BirthdayEmailJob
**Purpose**: Sole orchestration component for the daily birthday-email run (per Q4=A single-orchestrator decision, mirroring `AuthService`'s existing pattern in this project).

**Responsibilities**:
- Determine "today" in the Asia/Dhaka timezone (NFR-7)
- Query `UserRepository` for users whose `date_of_birth` month/day matches today, excluding soft-deleted users (`deleted_at` set) and users already emailed for this year's birthday (idempotency, FR-12)
- Call `EmailSender.send` for each matching user using the fixed template (FR-13)
- On a successful send, immediately record `last_birthday_email_sent_at` via `UserRepository` for that user (per-user, not batched at the end — so partial run failures don't lose idempotency progress already made)
- On a per-user send failure: log it and continue with the next user (does not abort the run, NFR-8); does **not** mark that user as sent, so a same-day re-run can retry them
- Log a structured run summary (matched / sent / failed counts) at the end of the run (NFR-8)

**Interface**: Plain Python class with an async `run() -> BirthdayJobRunSummary` method, invoked by the scheduler trigger; constructor takes `UserRepository` and `EmailSender`

---

### 14. BirthdayScheduler (wiring)
**Purpose**: Thin library-backed component that owns the APScheduler instance and its lifecycle — the scheduling equivalent of how `RateLimiter` wires `slowapi` into the app today.

**Responsibilities**:
- Configure an `AsyncIOScheduler` with a cron trigger fixed to `hour=0, minute=0` in the `Asia/Dhaka` timezone (NFR-7), calling `BirthdayEmailJob.run()`
- Start the scheduler during FastAPI startup (`lifespan`) and shut it down cleanly on app shutdown — `app/main.py` currently has no `lifespan` handler; this increment adds one

**Interface**: Module-level `start()`/`shutdown()` functions (or a small class), called from `app/main.py`'s new `lifespan` context manager

---

### Modified: UserRepository (existing component, extended)
**Added Responsibilities**:
- Query users by birthday month/day, excluding soft-deleted users and users already emailed this year (new method, supports `BirthdayEmailJob`)
- Update a user's `last_birthday_email_sent_at` (new method)
- Accept `date_of_birth` as an additional field in the existing `update_profile` method (Q2=A)

### Modified: UserService / UserUpdateRequest / UserProfile (existing `app/users` components, extended)
**Added Responsibilities**:
- `UserUpdateRequest` gains an optional `date_of_birth` field; `UserProfile` (and `AdminUserView`) expose it in responses
- `UserService.update_own_profile` (and `update_user`, for admin) pass `date_of_birth` through to `UserRepository.update_profile` — no new business rule beyond basic type validation (a plausible past date), consistent with how `first_name`/`last_name`/`email` are already handled

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

Per application-design-plan-login-audit.md: Q1=B (new `app/audit/` package, separated from `app/auth/`), Q2=A (a single `AuditLogService` owns both write and read paths), Q3=B (a new dedicated router, `app/audit/router.py`).

### 15. AuditLogService
**Purpose**: Sole orchestrator for the Login Audit Logging feature — owns both recording events (called by `AuthService`) and serving the admin read endpoint.

**Responsibilities**:
- `record(event_type, email, user_id, ip_address)`: persist a `LoginAuditLog` row AND emit a structured log line (FR-17, dual recording) in one call
- `list_events(limit, offset)`: paginated read for the admin endpoint (FR-16)
- Enforce FR-15's no-enumeration constraint: never accepts or exposes a "why" beyond a generic failure marker for `SIGNIN_FAILURE` events

**Interface**: Plain Python class, instantiated per-request via FastAPI dependency injection (constructor takes `LoginAuditLogRepository`)

---

### 16. LoginAuditLogRepository
**Purpose**: Data access for the new `LoginAuditLog` entity.

**Responsibilities**:
- Insert a new audit row; list rows paginated (ordered by most recent first)
- No business logic — pure data access, same repository pattern as `UserRepository`

**Interface**: Plain Python class wrapping an async SQLAlchemy session

---

### 17. AuditRouter (admin)
**Purpose**: HTTP API layer for the single new endpoint, `GET /admin/audit/logins`.

**Responsibilities**:
- Apply the existing `get_current_admin_user` dependency (same deny-by-default pattern as `app/users/admin_router.py`)
- Delegate to `AuditLogService.list_events`; marshal to the response schema
- Contains no business logic itself, same thin-router convention as every other router in this project

**Interface**: FastAPI `APIRouter` instance, mounted in `main.py`

---

### Modified: AuthService (existing component, extended)
**Added Responsibilities**:
- `signin`: on both the success path and the generic-failure path (BR-4), call `AuditLogService.record` — `SIGNIN_SUCCESS` with the resolved `user_id`; `SIGNIN_FAILURE` with `user_id` populated if the email matched a real account (wrong password) or `None` if it didn't (unknown email) — this internal distinction is admin-only (FR-15/NFR-11) and never reaches the HTTP response, which stays byte-identical across both failure cases per BR-4
- `logout`: call `AuditLogService.record` with `LOGOUT` after successfully revoking the refresh token

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

Per application-design-plan-tasks.md: Q1=A (new `app/tasks/` package, matching the established single-package-per-domain convention), Q2=A (the assignee-or-admin authorization check lives inside `TaskService`, not a router dependency — matches this project's existing precedent of services owning their own authorization checks).

### 18. TaskRouter
**Purpose**: HTTP API layer for the 5 task CRUD endpoints.

**Responsibilities**:
- Define routes: `POST /tasks`, `GET /tasks`, `GET /tasks/{task_id}`, `PATCH /tasks/{task_id}`, `DELETE /tasks/{task_id}`
- Apply `get_current_user` to every route (deny-by-default, NFR-12) — no additional per-route dependency for the assignee-or-admin check (that lives in `TaskService`, per Q2=A)
- Translate `TaskService` return values/exceptions into HTTP responses
- Contains no business logic itself, same thin-router convention as every other router in this project

**Interface**: FastAPI `APIRouter` instance, mounted in `main.py`

---

### 19. TaskService
**Purpose**: Sole orchestrator for the Tasks CRUD feature — owns all 5 operations directly, same single-orchestrator-per-package pattern as `AuthService`/`UserService`/`AuditLogService`.

**Responsibilities**:
- `create`: validate the assignee exists and is non-deleted (FR-18), validate `end_date >= start_date` (FR-22), persist via `TaskRepository`
- `list`/`get`: plain reads, no authorization beyond authentication (FR-20)
- `update`/`delete`: fetch the task, enforce the assignee-or-admin check (`current_user.id == task.assignee_id or current_user.is_admin`, per Q2=A) before applying any change; `update` re-validates `assignee_id` (if changed) and the date range (if either date changed)
- Raise domain exceptions on failure (not-found, validation, authorization) — consumed by the existing `GlobalExceptionHandlers`

**Interface**: Plain Python class, instantiated per-request via FastAPI dependency injection (constructor takes `TaskRepository` and `UserRepository` — the latter needed to validate `assignee_id`)

---

### 20. TaskRepository
**Purpose**: Data access for the new `Task` entity.

**Responsibilities**:
- CRUD-style access to `Task` rows (create, get-by-id, list-paginated, update, hard-delete)
- No business logic — pure data access, same repository pattern as `UserRepository`/`LoginAuditLogRepository`

**Interface**: Plain Python class wrapping an async SQLAlchemy session
