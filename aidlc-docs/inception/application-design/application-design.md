# Application Design — Authentication REST API

**Consolidated design document.** See also: `components.md`, `component-methods.md`, `services.md`, `component-dependency.md` for full detail on each section below.

## Design Decisions (from application-design-plan.md)
| # | Decision | Choice |
|---|---|---|
| 1 | Component organization | Feature/domain-grouped — single `auth` package containing routes, service, repository, schemas, models |
| 2 | Service layer split | Single `AuthService` handling all business logic directly; hashing/JWT via utility modules, not sub-services |
| 3 | Data access pattern | Repository pattern — `UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository` |
| 4 | Rate limiting placement | FastAPI middleware/dependency (e.g. `slowapi`), applied declaratively per-route |
| 5 | DB access style | Fully async (`asyncpg` + async SQLAlchemy); blocking operations (bcrypt, and any other identified blocking call) offloaded to threadpool as a general pattern |

## Proposed Directory Structure (Greenfield code organization)

```
app/
├── main.py                # FastAPI app init; registers AuthRouter, GlobalExceptionHandlers, RateLimiter
├── config.py               # Settings: DB URL, JWT secret, token lifetimes, rate limit thresholds (env vars)
├── db.py                    # Async SQLAlchemy engine + session factory
└── auth/
    ├── router.py             # AuthRouter — 7 endpoints
    ├── service.py             # AuthService — orchestration/business logic
    ├── repository.py          # UserRepository, PasswordResetTokenRepository, RefreshTokenRepository
    ├── models.py               # SQLAlchemy ORM models: User, PasswordResetToken, RefreshToken
    ├── schemas.py               # Pydantic request/response models
    ├── password_utils.py         # bcrypt hash/verify (threadpool-offloaded)
    ├── jwt_utils.py                # JWT issuance/validation
    ├── dependencies.py             # CurrentUserDependency
    ├── exceptions.py                # AuthExceptions (domain exceptions)
    └── exception_handlers.py         # GlobalExceptionHandlers
```

## Components Summary
See `components.md` for full detail. 11 components:
1. **AuthRouter** — HTTP API layer (7 endpoints)
2. **AuthService** — sole business-logic orchestrator
3. **UserRepository** — data access for `User`
4. **PasswordResetTokenRepository** — data access for `PasswordResetToken`
5. **RefreshTokenRepository** — data access for `RefreshToken`
6. **PasswordUtils** — bcrypt hashing/verification (threadpool-offloaded)
7. **JWTUtils** — JWT issuance/validation
8. **CurrentUserDependency** — FastAPI dependency resolving the authenticated user
9. **RateLimiter** — NFR-3 rate limiting for signin/forgot-password
10. **AuthExceptions** — domain exception types
11. **GlobalExceptionHandlers** — exception → generic HTTP response translation (SECURITY-09/15)

## Services Summary
See `services.md` for full detail. Single service (`AuthService`) with 7 orchestration flows, one per endpoint, each mapped to FR-1 through FR-7 in `requirements.md`.

## Component Dependencies Summary
See `component-dependency.md` for the full matrix and data-flow diagrams. Key points:
- All components run in a single monolithic process — no network calls between components
- `AuthRouter` → `AuthService` → (`Repositories` + `PasswordUtils` + `JWTUtils`) is the standard call chain
- Exceptions flow up to `GlobalExceptionHandlers`, never handled ad-hoc in routers
- Async end-to-end, with bcrypt calls specifically threadpool-offloaded

## Traceability to Requirements
| Component/Service Flow | Functional Requirement(s) |
|---|---|
| AuthService.signup | FR-1, FR-8, FR-9 |
| AuthService.signin | FR-2 |
| AuthService.refresh_tokens | FR-3 |
| AuthService.request_password_reset | FR-4 |
| AuthService.reset_password | FR-5, FR-9 |
| AuthService.get_current_user_profile / CurrentUserDependency | FR-6 |
| AuthService.logout | FR-7 |
| User / PasswordResetToken / RefreshToken models | FR-8 |
| RateLimiter | NFR-3 |
| GlobalExceptionHandlers | SECURITY-09, SECURITY-15 |
| PasswordUtils | SECURITY-12, FR-9 |

## Deferred to Functional Design (Construction Phase)
- Exact validation logic and error messages per field
- Exact JWT claim structure and signing algorithm parameters
- Exact rate-limit thresholds/windows
- Exact SQLAlchemy model field types/constraints/indexes
- Test data generators for property-based tests (PBT-07)

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

### Design Decisions (from application-design-plan-birthday-email.md)
| # | Decision | Choice |
|---|---|---|
| 1 | Component placement | Inside the existing `app/auth` package (no new top-level package) |
| 2 | `date_of_birth` settability | Via the existing self-service `PATCH /users/me` profile-update path |
| 3 | Email sender scope | General-purpose `EmailSender` utility, not birthday-specific |
| 4 | Job/query structure | Single `BirthdayEmailJob` orchestrator (matches `AuthService` precedent), no separate query service |

### Directory Structure Additions
```
app/
└── auth/
    ├── email_sender.py     # EmailSender — general-purpose SMTP delivery
    ├── birthday_job.py      # BirthdayEmailJob — daily orchestration
    └── scheduler.py           # BirthdayScheduler — APScheduler wiring (start/shutdown)
```
`app/main.py` gains a `lifespan` context manager (none exists today) that calls `BirthdayScheduler.start`/`shutdown`. `app/users/schemas.py` (`UserUpdateRequest`, `UserProfile`, `AdminUserView`) and `app/users/service.py` (`update_own_profile`, `update_user`) gain `date_of_birth` support, passed through to the existing `UserRepository.update_profile`.

### Components Summary (additions)
See `components.md` for full detail. 3 new components, 2 existing components extended:
12. **EmailSender** — general-purpose SMTP delivery utility (new)
13. **BirthdayEmailJob** — sole orchestrator for the daily run (new)
14. **BirthdayScheduler** — APScheduler wiring/lifecycle (new)
- **UserRepository** *(extended)* — birthday-match query + idempotency write + `date_of_birth` in `update_profile`
- **UserService**/`app/users` schemas *(extended)* — `date_of_birth` passthrough in self-service profile update

### Services Summary (additions)
See `services.md` for full detail. One new orchestrator (`BirthdayEmailJob`), triggered by `BirthdayScheduler` rather than an HTTP route — the first component in the codebase with no HTTP entrypoint (FR-14).

### Component Dependencies Summary (additions)
See `component-dependency.md` for the full matrix and data-flow diagram. Key points:
- `BirthdayScheduler → BirthdayEmailJob → (UserRepository + EmailSender)` is the new call chain, fully in-process like the existing `AuthRouter → AuthService` chain
- No new network/service boundaries — `EmailSender` is the only component making an external call (to an SMTP server) outside of Postgres

### Traceability to Requirements (additions)
| Component/Service Flow | Functional/Non-Functional Requirement(s) |
|---|---|
| BirthdayEmailJob.run | FR-11, FR-12, FR-13, FR-14 |
| UserRepository.get_birthday_matches / mark_birthday_email_sent | FR-11, FR-12 |
| EmailSender | NFR-6 |
| BirthdayScheduler | NFR-7 |
| Structured run-summary logging in BirthdayEmailJob | NFR-8 |
| UserRepository.update_profile (date_of_birth) / UserService (app/users) | FR-10 |

### Deferred to Functional Design (Construction Phase) — additions
- Exact `date_of_birth`/`last_birthday_email_sent_at` column types/constraints and the Alembic migration
- Exact email template text (subject/body wording)
- Exact structured-log field names/shape for the run summary
- Exact SMTP/APScheduler library choices and config keys (finalized in NFR Requirements)

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

### Design Decisions (from application-design-plan-login-audit.md)
| # | Decision | Choice |
|---|---|---|
| 1 | Package location | New `app/audit/` package, separate from `app/auth/` |
| 2 | Write/read path structure | Single `AuditLogService` owns both, called by `AuthService` (writes) and the new admin router (reads) |
| 3 | Admin router location | New dedicated `app/audit/router.py` |

### Directory Structure Additions
```
app/
└── audit/
    ├── __init__.py
    ├── models.py       # LoginAuditLog SQLModel, LoginAuditEventType enum
    ├── repository.py     # LoginAuditLogRepository
    ├── service.py          # AuditLogService
    ├── schemas.py            # LoginAuditLogView, LoginAuditLogListResponse
    └── router.py                # GET /admin/audit/logins
```
`app/auth/service.py` (`AuthService.signin`/`logout`) and `app/auth/router.py` (`AuthRouter`) are extended, not replaced. `app/main.py` gains one more `include_router` call.

### Components Summary (additions)
See `components.md` for full detail. 3 new components, 1 existing component extended:
15. **AuditLogService** — orchestrates both write and read paths (new)
16. **LoginAuditLogRepository** — data access for `LoginAuditLog` (new)
17. **AuditRouter** — admin-only `GET /admin/audit/logins` (new)
- **AuthService** *(extended)* — `signin`/`logout` gain `ip_address` and call `AuditLogService.record`

### Services Summary (additions)
See `services.md` for full detail. One new orchestrator (`AuditLogService`) — this project's second orchestrator overall (alongside `AuthService`/`BirthdayEmailJob`), deliberately separated because audit logging is a distinct concern called *from* the authentication flow rather than part of it.

### Component Dependencies Summary (additions)
See `component-dependency.md` for the full matrix and data-flow diagram. Key points:
- First cross-package dependency in the codebase: `app.auth` (`AuthService`) → `app.audit` (`AuditLogService`)
- `AuditLogService.record` must run and commit on `AuthService.signin`'s failure path too, before the existing exception is raised — sequencing detail flagged for Functional Design

### Traceability to Requirements (additions)
| Component/Service Flow | Functional/Non-Functional Requirement(s) |
|---|---|
| AuditLogService.record (called from AuthService.signin/logout) | FR-15, FR-17 |
| AuditLogService.list_events / AuditRouter | FR-16 |
| LoginAuditLogRepository | FR-15 |
| No-enumeration handling in AuditLogService.record | NFR-11 |
| Indefinite retention (no cleanup logic introduced) | NFR-10 |

### Deferred to Functional Design (Construction Phase) — additions
- Exact `LoginAuditLog` column types/constraints, indexes, and the Alembic migration
- Exact structured-log field names/shape for audit log lines
- Exact pagination response shape for `GET /admin/audit/logins` (matching or diverging from `GET /admin/users`'s `UserListResponse` convention)

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

### Design Decisions (from application-design-plan-tasks.md)
| # | Decision | Choice |
|---|---|---|
| 1 | Package location | New `app/tasks/` package (matches the established single-package-per-domain convention) |
| 2 | Assignee-or-admin check placement | Inside `TaskService.update`/`delete` (fetch-then-check), not a router-level dependency |

### Directory Structure Additions
```
app/
└── tasks/
    ├── __init__.py
    ├── models.py       # Task SQLModel, TaskStatus enum
    ├── repository.py     # TaskRepository
    ├── service.py           # TaskService
    ├── schemas.py              # TaskCreateRequest, TaskUpdateRequest, TaskView, TaskListResponse
    └── router.py                  # POST/GET/GET{id}/PATCH/DELETE /tasks
```
`app/main.py` gains one more `include_router` call.

### Components Summary (additions)
See `components.md` for full detail. 3 new components, no existing components modified:
18. **TaskRouter** — 5 CRUD endpoints under `/tasks` (new)
19. **TaskService** — sole orchestrator, owns the assignee-or-admin authorization check (new)
20. **TaskRepository** — data access for `Task` (new)

### Services Summary (additions)
See `services.md` for full detail. One new orchestrator (`TaskService`) — this project's third orchestrator overall (alongside `AuthService`/`AuditLogService`, plus `BirthdayEmailJob` for the scheduler-triggered path). Unlike every prior authorization check in this codebase (pure identity/role, no resource context), `TaskService`'s assignee-or-admin check is the first to depend on a specific fetched resource.

### Component Dependencies Summary (additions)
See `component-dependency.md` for the full matrix and data-flow diagram. Key points:
- Second cross-package dependency in the codebase: `app.tasks` (`TaskService`) → `app.users`/`app.auth` (`UserRepository`, read-only, for assignee validation) — following the precedent set by `app.auth` → `app.audit`
- No new network/service boundaries — same in-process monolith as every other component

### Traceability to Requirements (additions)
| Component/Service Flow | Functional/Non-Functional Requirement(s) |
|---|---|
| TaskService.create | FR-18, FR-19, FR-22 |
| TaskService.list / TaskService.get | FR-20 |
| TaskService.update / TaskService.delete | FR-18, FR-21, FR-22 |
| TaskRepository | FR-18, FR-21 |
| Deny-by-default on all `/tasks` routes | NFR-12 |
| Enforced FK on `assignee_id` | NFR-13 |

### Deferred to Functional Design (Construction Phase) — additions
- Exact `Task` column types/constraints, indexes, and the Alembic migration
- Exact validation error shapes/messages for the FK and date-range checks
- Exact pagination response shape for `GET /tasks` (matching the `UserListResponse`/`LoginAuditLogListResponse` convention)
