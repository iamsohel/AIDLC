# Component Dependency Matrix — Authentication REST API

## Dependency Matrix

| Component | Depends On |
|---|---|
| `AuthRouter` | `AuthService`, `CurrentUserDependency`, `RateLimiter` |
| `AuthService` | `UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository`, `PasswordUtils`, `JWTUtils`, `AuthExceptions` |
| `CurrentUserDependency` | `JWTUtils`, `UserRepository`, `AuthExceptions` |
| `UserRepository` | Async SQLAlchemy session (`db.py`), `User` ORM model |
| `PasswordResetTokenRepository` | Async SQLAlchemy session (`db.py`), `PasswordResetToken` ORM model |
| `RefreshTokenRepository` | Async SQLAlchemy session (`db.py`), `RefreshToken` ORM model |
| `PasswordUtils` | `bcrypt` library, threadpool executor (`asyncio.to_thread`) |
| `JWTUtils` | JWT library (e.g. `python-jose` / `PyJWT`), app config (signing secret, lifetimes) |
| `RateLimiter` | Rate-limiting library (e.g. `slowapi`), app config (limits) |
| `GlobalExceptionHandlers` | `AuthExceptions` |
| `main.py` | `AuthRouter`, `GlobalExceptionHandlers`, `RateLimiter`, `db.py`, `config.py` |

## Communication Patterns
- **Router → Service**: direct async method calls (in-process, no network hop — single monolithic service)
- **Service → Repositories**: direct async method calls; repositories are injected into `AuthService` via FastAPI's dependency injection at request scope
- **Service → Utility modules**: direct calls; `PasswordUtils` hashing/verification calls are awaited but internally run via threadpool (`asyncio.to_thread`) since bcrypt is blocking/CPU-bound (per Q5)
- **Router → CurrentUserDependency**: FastAPI `Depends()` mechanism, resolved before the route handler body executes
- **Exceptions → HTTP responses**: `AuthService` raises typed `AuthExceptions`; these propagate up through `AuthRouter` and are caught by `GlobalExceptionHandlers` registered on the FastAPI app — routers do not contain their own try/except blocks for domain errors

## Data Flow (illustrative — Signin)

```
Client
  │  POST /auth/signin {email, password}
  ▼
RateLimiter (per-IP/account throttle check)
  ▼
AuthRouter.signin
  ▼
AuthService.signin(email, password)
  │
  ├─▶ UserRepository.get_by_email(email) ──▶ Postgres
  │
  ├─▶ PasswordUtils.verify_password(password, hash)  [threadpool]
  │
  ├─▶ JWTUtils.create_access_token / create_refresh_token
  │
  └─▶ RefreshTokenRepository.create(...) ──▶ Postgres
  ▼
AuthRouter returns TokenPair (200) — or
GlobalExceptionHandlers returns generic 401 (InvalidCredentialsError)
```

## Data Flow (illustrative — Reset Password)

```
Client
  │  POST /auth/reset-password {token, new_password}
  ▼
AuthRouter.reset_password
  ▼
AuthService.reset_password(token, new_password)
  │
  ├─▶ PasswordResetTokenRepository.get_by_token_hash ──▶ Postgres
  │       (raise generic error if missing/expired/used)
  │
  ├─▶ PasswordUtils.hash_password(new_password)  [threadpool]
  │
  ├─▶ UserRepository.update_password_hash ──▶ Postgres
  │
  ├─▶ PasswordResetTokenRepository.mark_used ──▶ Postgres
  │
  └─▶ RefreshTokenRepository.revoke_all_for_user ──▶ Postgres
  ▼
AuthRouter returns generic acknowledgement (200)
```

## Notes
- No inter-service network calls exist — this is a single monolithic FastAPI process, so all "dependencies" above are in-process Python object graphs wired via FastAPI's dependency injection, not network/service-mesh boundaries.
- Async is the default execution mode end-to-end (Q5); the only deliberate threadpool offload is for `bcrypt` calls inside `PasswordUtils`, and any other operation later identified as blocking follows the same general pattern.

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

### Dependency Matrix Additions

| Component | Depends On |
|---|---|
| `BirthdayScheduler` | `APScheduler` library, `BirthdayEmailJob`, app config (Asia/Dhaka timezone constant) |
| `BirthdayEmailJob` | `UserRepository` (extended), `EmailSender` |
| `EmailSender` | SMTP client library (e.g. `aiosmtplib`), app config (SMTP host/port/credentials) |
| `UserRepository` *(extended)* | (unchanged deps) — plus no new external deps for the new query/update methods |
| `UserService` (`app/users`) *(extended)* | (unchanged deps) — now also passes `date_of_birth` through to `UserRepository.update_profile` |
| `main.py` *(extended)* | now also wires a `lifespan` context manager calling `BirthdayScheduler.start`/`shutdown` |

### Communication Patterns (additions)
- **Scheduler → Job**: `BirthdayScheduler`'s cron trigger calls `BirthdayEmailJob.run()` directly (in-process, no HTTP hop) — there is deliberately no router in this path (FR-14)
- **Job → Repository/Sender**: direct async method calls, same pattern as `AuthService → Repositories/Utils`
- **Users self-service → Repository**: `PATCH /users/me` now carries `date_of_birth` through the existing `UserService.update_own_profile → UserRepository.update_profile` chain, unchanged pattern otherwise

### Data Flow (illustrative — Daily Birthday Run)

```
APScheduler cron trigger (00:00 Asia/Dhaka)
  ▼
BirthdayScheduler
  ▼
BirthdayEmailJob.run()
  │
  ├─▶ UserRepository.get_birthday_matches(month, day) ──▶ Postgres
  │
  ├─▶ for each matched user:
  │     ├─▶ EmailSender.send(user.email, subject, body) ──▶ SMTP server
  │     └─▶ UserRepository.mark_birthday_email_sent(user.id, today) ──▶ Postgres  [on success only]
  │
  └─▶ log structured run summary (matched/sent/failed)
```

### Notes (additions)
- This is the first component in the codebase with no HTTP entrypoint at all — it is triggered purely by the in-process scheduler, consistent with FR-14 (no HTTP surface for this feature)
- `EmailSender` is deliberately reusable beyond this feature (Q3=A) — it has no birthday-specific knowledge; all birthday-specific logic (matching, idempotency, template content) lives in `BirthdayEmailJob`

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

### Dependency Matrix Additions

| Component | Depends On |
|---|---|
| `AuditLogService` | `LoginAuditLogRepository`, structured logging module (`app/logging_config.py`) |
| `LoginAuditLogRepository` | Async SQLAlchemy session (`db.py`), `LoginAuditLog` ORM model |
| `AuditRouter` | `AuditLogService`, `get_current_admin_user` (existing dependency) |
| `AuthService` *(extended)* | now also depends on `AuditLogService` — the first cross-package dependency in this codebase (`app.auth` → `app.audit`), since `AuthService.signin`/`logout` call it directly |
| `AuthRouter` *(extended)* | now also extracts client IP via the existing `get_remote_address` (already imported for rate limiting) and passes it into `AuthService.signin`/`logout` |

### Communication Patterns (additions)
- **AuthService → AuditLogService**: direct async method call, in-process — no different from any other repository/utility call `AuthService` already makes; the only notable thing is it's the first dependency crossing a package boundary (`app.auth` → `app.audit`) rather than staying within one package
- **AuditRouter → AuditLogService**: same thin-router-delegates-to-orchestrator pattern as every other router in this project

### Data Flow (illustrative — Signin, Both Outcomes)

```
Client
  │  POST /auth/signin {email, password}
  ▼
RateLimiter (unchanged)
  ▼
AuthRouter.signin — extracts ip_address via get_remote_address(request)
  ▼
AuthService.signin(email, password, ip_address)
  │
  ├─▶ UserRepository.get_by_email(email) ──▶ Postgres
  │
  ├─▶ PasswordUtils.verify_password(...)  [threadpool]
  │
  ├─▶ (success) JWTUtils.create_*_token / RefreshTokenRepository.create
  │   (failure) raise InvalidCredentialsError (BR-4, unchanged)
  │
  └─▶ AuditLogService.record(SIGNIN_SUCCESS | SIGNIN_FAILURE, email, user_id_or_None, ip_address)
        │
        ├─▶ LoginAuditLogRepository.create(...) ──▶ Postgres
        └─▶ structured log line (request_id-correlated, same logger as everywhere else)
  ▼
AuthRouter returns TokenPair (200) — or GlobalExceptionHandlers returns generic 401
```

### Notes (additions)
- `AuditLogService.record` is called on the failure path too — it must run (and its DB write must commit) even though `AuthService.signin` is about to raise an exception; this needs explicit sequencing in Code Generation (record before raising, not in a `finally`/exception handler that might not have access to the resolved `user_id`)

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

### Dependency Matrix Additions

| Component | Depends On |
|---|---|
| `TaskRouter` | `TaskService`, `get_current_user` (existing dependency) |
| `TaskService` | `TaskRepository` (new), `UserRepository` (existing — assignee validation, the second cross-package dependency in this codebase after `app.auth` → `app.audit`) |
| `TaskRepository` | Async SQLAlchemy session (`db.py`), `Task` ORM model |

### Communication Patterns (additions)
- **TaskRouter → TaskService**: same thin-router-delegates-to-orchestrator pattern as every other router in this project
- **TaskService → UserRepository**: direct async call, read-only (assignee existence/non-deleted check) — `TaskService` never writes to `User`
- **Authorization check location**: unlike `get_current_admin_user` (a pure router-level dependency with no resource context), the assignee-or-admin check happens *inside* `TaskService.update`/`delete`, after the task itself has been fetched — this is a new pattern for this codebase (Q2=A), not a router dependency

### Data Flow (illustrative — Update Task)

```
Client
  │  PATCH /tasks/{task_id} {...fields...}
  ▼
TaskRouter.update_task — get_current_user resolves the caller
  ▼
TaskService.update(task_id, current_user, fields)
  │
  ├─▶ TaskRepository.get_by_id(task_id) ──▶ Postgres  (404 if missing)
  │
  ├─▶ authorization check: current_user.id == task.assignee_id or current_user.is_admin
  │       (403 if neither — no DB write attempted)
  │
  ├─▶ (if assignee_id changing) UserRepository.get_by_id(new_assignee_id) ──▶ Postgres
  │
  ├─▶ (if either date changing) validate end_date >= start_date
  │
  └─▶ TaskRepository.update(...) ──▶ Postgres
  ▼
TaskRouter returns the updated task (200) — or GlobalExceptionHandlers returns 404/403/422
```

### Notes (additions)
- This is the second cross-package dependency in the codebase (`app.tasks` → `app.users`, following `app.auth` → `app.audit`) — `TaskService` reads `User` rows but never writes them
- The assignee-or-admin authorization check is deliberately placed after the not-found check (a missing task returns 404 regardless of caller identity, never 403) — consistent with not leaking existence information beyond what FR-20's unrestricted-read already makes public anyway
