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
