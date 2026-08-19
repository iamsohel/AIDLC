# Services — Authentication REST API

Per Q2=A, this design uses a **single orchestration service** (`AuthService`) rather than multiple specialized services. Password hashing and JWT operations are implemented as **utility modules** (`PasswordUtils`, `JWTUtils`), not standalone services with their own orchestration responsibilities.

---

## AuthService

**Definition**: The sole business-logic orchestration component for the `auth` feature. Every API route delegates directly to one `AuthService` method.

**Responsibilities**:
- Own all business rules from `requirements.md` (FR-1 through FR-9)
- Coordinate repositories (`UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository`) and utility modules (`PasswordUtils`, `JWTUtils`)
- Enforce cross-cutting security behaviors: generic error responses (no user enumeration on signin/forgot-password), single-use reset tokens, refresh token revocation cascades

### Orchestration Patterns (per endpoint)

**Signup** (`AuthRouter.signup` → `AuthService.signup`):
1. Check `UserRepository.get_by_email` for existing account → raise `EmailAlreadyRegisteredError` if found
2. Validate password length (policy, FR-9) — enforced at schema level (Pydantic) and re-checked in service
3. `PasswordUtils.hash_password` (threadpool-offloaded)
4. `UserRepository.create`
5. Return public profile (never the hash)

**Signin** (`AuthRouter.signin` → `AuthService.signin`, rate-limited via `RateLimiter`):
1. `UserRepository.get_by_email`
2. If not found OR `PasswordUtils.verify_password` fails → raise generic `InvalidCredentialsError` (same error either way)
3. `JWTUtils.create_access_token` + `create_refresh_token`
4. `RefreshTokenRepository.create` (track for future revocation)
5. Return token pair

**Refresh** (`AuthRouter.refresh` → `AuthService.refresh_tokens`):
1. `JWTUtils.decode_refresh_token` → raise on expired/malformed
2. `RefreshTokenRepository.get_by_identifier` → raise if not found or already revoked
3. Rotate: `RefreshTokenRepository.revoke` (old) + `JWTUtils.create_refresh_token` (new) + `RefreshTokenRepository.create` (new)
4. `JWTUtils.create_access_token` (new)
5. Return new token pair

**Forgot Password** (`AuthRouter.forgot_password` → `AuthService.request_password_reset`, rate-limited):
1. `UserRepository.get_by_email`
2. If found: generate token, `PasswordResetTokenRepository.create` (24h expiry per FR-4), log token to console (dev-mode, SECURITY-03 flagged exception)
3. If not found: do nothing
4. Always return the same generic acknowledgement regardless of branch taken (no enumeration)

**Reset Password** (`AuthRouter.reset_password` → `AuthService.reset_password`):
1. `PasswordResetTokenRepository.get_by_token_hash` → raise generic error if not found/expired/used
2. Validate new password policy
3. `PasswordUtils.hash_password` → `UserRepository.update_password_hash`
4. `PasswordResetTokenRepository.mark_used`
5. `RefreshTokenRepository.revoke_all_for_user` (force re-login everywhere, FR-5)

**Get Current User** (`AuthRouter.get_current_user` → resolved via `CurrentUserDependency`, `AuthService.get_current_user_profile` for symmetry):
1. `CurrentUserDependency` already resolved and validated the user
2. Return public profile

**Logout** (`AuthRouter.logout` → `AuthService.logout`):
1. `CurrentUserDependency` validates access token
2. `RefreshTokenRepository.revoke` on the presented refresh token

---

## Non-Service Utility Modules (for clarity, per Q2=A these are NOT services)
- **PasswordUtils**: stateless hashing/verification functions
- **JWTUtils**: stateless token issuance/validation functions

These are invoked directly by `AuthService` — they do not participate in orchestration and have no business-rule awareness.

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

Per application-design-plan-birthday-email.md Q4=A, this increment follows the same **single orchestration service** precedent as `AuthService`: `BirthdayEmailJob` is the sole orchestrator, `EmailSender` is a non-orchestrating utility module (same relationship as `PasswordUtils`/`JWTUtils` to `AuthService`).

## BirthdayEmailJob

**Definition**: The sole orchestration component for the daily birthday-email run. Triggered by `BirthdayScheduler`, not by an HTTP route (FR-14 — no API surface).

**Responsibilities**:
- Own the run's business rules from `requirements.md` (FR-11 through FR-14)
- Coordinate `UserRepository` (query + idempotency writes) and `EmailSender` (delivery)

### Orchestration Pattern

**Daily Run** (`BirthdayScheduler` cron trigger → `BirthdayEmailJob.run`):
1. Resolve today's date in the `Asia/Dhaka` timezone
2. `UserRepository.get_birthday_matches(month, day)` — active users with a matching birthday, already-sent-this-year users excluded at the query level
3. For each matched user:
   a. `EmailSender.send(user.email, subject, body)` (fixed template, FR-13)
   b. On success: `UserRepository.mark_birthday_email_sent(user.id, today)` immediately (per-user, not batched)
   c. On failure: log the failure (user id, not full email content) and continue to the next user — do not mark as sent
4. Log a structured summary: matched count, sent count, failed count

---

## Non-Service Utility Module (addition)
- **EmailSender**: stateless-ish SMTP delivery wrapper (holds only its SMTP client config) — invoked directly by `BirthdayEmailJob`, no orchestration or business-rule awareness of its own, same relationship pattern as `PasswordUtils`/`JWTUtils` to `AuthService`

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

Per application-design-plan-login-audit.md Q2=A, this increment introduces a second orchestrator, `AuditLogService`, living in a new `app/audit/` package (Q1=B) — a deliberate departure from this project's usual "one orchestrator per package" pattern, since audit logging is a distinct concern from authentication itself and is called *from* `AuthService`, not merged into it.

## AuditLogService

**Definition**: Orchestrator for both the write path (recording signin/logout events) and read path (serving the admin listing). Called by `AuthService` for writes, and by `AuditRouter` for reads.

**Responsibilities**:
- Own FR-15/FR-16/FR-17 from `requirements.md`
- Coordinate `LoginAuditLogRepository` (persistence) and the structured logging module (dual recording, FR-17)
- Enforce the no-enumeration constraint on what's captured for `SIGNIN_FAILURE` events (a generic marker only — see `business-rules.md` for the increment's BR additions)

### Orchestration Patterns

**Signin, both outcomes** (`AuthService.signin` → `AuditLogService.record`):
1. `AuthService.signin` completes its existing logic (BR-4: identical response for both failure branches)
2. Immediately before returning (success) or raising (failure), call `AuditLogService.record(event_type, email, user_id, ip_address)` — `user_id` is the resolved user for success, or for failure: the matched user's id if the email exists (wrong password) else `None`
3. `AuditLogService.record` → `LoginAuditLogRepository.create` (DB write) + a structured log line (FR-17) — both happen before the method returns, so a signin's audit trail is never "eventually consistent"

**Logout** (`AuthService.logout` → `AuditLogService.record`):
1. `AuthService.logout` completes its existing logic (revoke the refresh token)
2. Call `AuditLogService.record("LOGOUT", user.email, user.id, ip_address)`

**Admin Listing** (`AuditRouter.list_login_audit_events` → `AuditLogService.list_events`):
1. `get_current_admin_user` dependency resolves and authorizes the caller (same as every other `/admin/*` route)
2. `AuditLogService.list_events(limit, offset)` → `LoginAuditLogRepository.list_recent` + `count`
3. Return paginated response, same shape convention as `GET /admin/users`

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

Per application-design-plan-tasks.md Q2=A, `TaskService` owns the assignee-or-admin authorization check itself (fetch-then-check) rather than a router-level dependency — the first orchestrator in this project whose authorization logic depends on a specific fetched resource, not just the caller's identity/role.

## TaskService

**Definition**: The sole business-logic orchestration component for the `tasks` feature. Every `/tasks` route delegates directly to one `TaskService` method.

**Responsibilities**:
- Own all business rules from `requirements.md` (FR-18 through FR-22)
- Coordinate `TaskRepository` (task persistence) and `UserRepository` (assignee existence/non-deleted validation)
- Enforce the assignee-or-admin rule on mutation (FR-21) — the only cross-cutting security behavior specific to this feature

### Orchestration Patterns (per endpoint)

**Create** (`TaskRouter.create_task` → `TaskService.create`):
1. `UserRepository.get_by_id(assignee_id)` → raise a validation error if missing or soft-deleted (FR-18)
2. Validate `end_date >= start_date` (FR-22) → raise a validation error otherwise
3. `TaskRepository.create`
4. Return the created task's full representation

**List** (`TaskRouter.list_tasks` → `TaskService.list`):
1. `TaskRepository.list_paginated(limit, offset)` + `count` — no authorization beyond authentication (FR-20)
2. Return paginated response, same shape convention as `GET /admin/users`/`GET /admin/audit/logins`

**Get** (`TaskRouter.get_task` → `TaskService.get`):
1. `TaskRepository.get_by_id` → raise not-found if missing
2. Return the task's full representation — no authorization beyond authentication (FR-20)

**Update** (`TaskRouter.update_task` → `TaskService.update`):
1. `TaskRepository.get_by_id` → raise not-found if missing
2. Check `current_user.id == task.assignee_id or current_user.is_admin` → raise an authorization error otherwise (FR-21)
3. If `assignee_id` is being changed: re-validate via `UserRepository.get_by_id` (same rule as create)
4. If either date is being changed: re-validate `end_date >= start_date` using the resulting values
5. `TaskRepository.update`
6. Return the updated task's full representation

**Delete** (`TaskRouter.delete_task` → `TaskService.delete`):
1. `TaskRepository.get_by_id` → raise not-found if missing
2. Check `current_user.id == task.assignee_id or current_user.is_admin` → raise an authorization error otherwise (FR-21)
3. `TaskRepository.delete` (hard delete, per FR-21)
