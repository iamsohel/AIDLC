# Application Design Plan — Authentication REST API

**Role**: Software architect
**Scope**: High-level component identification and service layer design for the `auth-api` FastAPI service. Detailed business logic (validation rules, exact hashing/JWT algorithms parameters, etc.) is deferred to Functional Design in the Construction phase.

## Execution Checklist

- [x] Step 1: Analyze requirements.md and stories.md for business capabilities (DONE as part of this plan's drafting)
- [x] Step 2: Ask clarifying questions on component/service organization (this document)
- [x] Step 3: Collect and analyze answers for ambiguity (Q5 clarified via application-design-clarification-questions.md)
- [x] Step 4: Generate `components.md` — component definitions and responsibilities
- [x] Step 5: Generate `component-methods.md` — method signatures per component
- [x] Step 6: Generate `services.md` — service definitions and orchestration
- [x] Step 7: Generate `component-dependency.md` — dependency matrix and data flow
- [x] Step 8: Generate `application-design.md` — consolidated design document
- [x] Step 9: Present completion message and request approval

## Business Capabilities Identified (from requirements.md / stories.md)

- Account creation (signup) with password hashing
- Credential verification and token issuance (signin)
- Token refresh/rotation
- Password recovery (forgot-password, reset-password) with single-use tokens
- Authenticated profile retrieval (get-current-user)
- Session termination (logout / refresh token revocation)
- Cross-cutting: rate limiting (signin, forgot-password), generic error responses, no user enumeration

## Clarifying Questions

### Question 1 — Component Organization

How should the codebase be organized at the top level?

A) Layered by technical concern — `routers/`, `services/`, `repositories/`, `schemas/`, `models/` (classic FastAPI layout)

B) Grouped by feature/domain — a single `auth/` module containing its own routes, service, repository, schemas (since this is a single-domain service)

C) Hybrid — one `auth` feature package, but internally split into `router.py`, `service.py`, `repository.py`, `schemas.py` (feature-first, layered-within)

D) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2 — Service Layer Split

The business logic spans password hashing, JWT issuance/rotation/revocation, and password-reset token lifecycle. How should this be split into services?

A) Single `AuthService` handling signup, signin, refresh, logout, get-current-user, forgot/reset-password directly (password hashing and JWT calls made inline via utility modules, not separate services)

B) Split into `AuthService` (orchestrates signup/signin/logout/me), `TokenService` (JWT issuance, validation, rotation, revocation), and `PasswordResetService` (forgot/reset-password flow) — all called from thin API routers

C) Fully granular: separate `PasswordHashingService`, `TokenService`, `PasswordResetService`, `UserService`, with no top-level `AuthService` orchestrator — routers call the needed services directly

D) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3 — Data Access Pattern

How should database access be structured for `User`, `PasswordResetToken`, and `RefreshToken`?

A) Repository pattern — dedicated `UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository` classes abstract all DB queries away from services

B) Services use the SQLAlchemy session/ORM models directly — no repository abstraction layer

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4 — Rate Limiting Placement

NFR-3 requires rate limiting on signin and forgot-password. Where should this logic live?

A) FastAPI middleware/dependency (e.g., `slowapi`) applied declaratively per-route

B) A dedicated `RateLimiterService`/component called explicitly at the start of the relevant service methods

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5 — Database Access Style

Should database access be synchronous or asynchronous?

A) Fully async — `asyncpg` + async SQLAlchemy, matching FastAPI's native async request handling

B) Synchronous — standard SQLAlchemy session, run via FastAPI's threadpool support for sync routes

C) Other (please describe after [Answer]: tag below)

[Answer]: A with threadpool support

---

**Instructions**: Please fill in the letter choice after each `[Answer]:` tag. If none of the options match your needs, choose the last option (Other) and describe your preference. Let me know when you're done (e.g., "done", "check now").
