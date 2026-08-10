# Unit of Work — auth-api

## Unit Definition
**Name**: `auth-api`
**Type**: Monolith (single deployable unit)
**Terminology**: This is a "Service" in AI-DLC terms (independently deployable), containing one logical "Module" (`auth`).

## Responsibilities
The `auth-api` unit owns the entire authentication domain end-to-end:
- Account signup and credential storage
- Credential verification and JWT token issuance
- Token refresh/rotation and revocation
- Password recovery (forgot/reset password)
- Authenticated profile retrieval
- Session termination (logout)
- All cross-cutting concerns scoped to authentication: rate limiting on sensitive endpoints, generic/non-enumerating error responses, structured audit-relevant logging of auth events

## Logical Modules (within the unit)
| Module | Contents |
|---|---|
| `auth` | Router, service, repositories, ORM models, schemas, password/JWT utilities, dependencies, exceptions, exception handlers (as defined in `application-design.md`) |
| *(root)* | `main.py` (app wiring), `config.py` (settings), `db.py` (async DB session) — thin composition root, not a separate module |

## Code Organization Strategy (Greenfield)
Per Application Design, the unit uses **feature-grouped** organization: a single `app/auth/` package rather than top-level `routers/`, `services/`, `repositories/` directories. This matches the single-bounded-context nature of the unit — there is no benefit to layering by technical concern when there is only one feature.

```
app/
├── main.py
├── config.py
├── db.py
└── auth/
    ├── router.py
    ├── service.py
    ├── repository.py
    ├── models.py
    ├── schemas.py
    ├── password_utils.py
    ├── jwt_utils.py
    ├── dependencies.py
    ├── exceptions.py
    └── exception_handlers.py
```

Application code lives at the workspace root (`E:\Code\AIDLC2\app\...`), per the AI-DLC critical rule that application code is never placed inside `aidlc-docs/`.

## Deployment Model
- Single Python process, run locally via `uvicorn` (NFR-4)
- No containerization, no cloud infrastructure, no multi-instance scaling in this scope
- Configuration via environment variables / `.env` file (excluded from version control)

## Why a Single Unit (Rationale)
- requirements.md explicitly scopes this as "a self-contained authentication service" with "no external integrations, no UI"
- All 7 user stories (US-1..US-7) belong to one bounded context (authentication) with no natural seams for splitting into independently deployable services
- Local-dev-only deployment target (NFR-4) removes any infrastructure-driven pressure to decompose further
- Splitting a system this small into multiple units would add coordination overhead (Step 5 of workflow-planning.md's Multi-Module Coordination Analysis) with no corresponding benefit
