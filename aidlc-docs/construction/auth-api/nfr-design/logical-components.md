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
- No message queue / background job runner (no async-processing requirement exists)
- No circuit breaker / retry library (Resiliency Baseline disabled)
