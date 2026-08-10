# NFR Design Patterns — auth-api

## Resilience Patterns
- **DB connection pooling**: Explicit pool configuration on the async SQLAlchemy/SQLModel engine — `pool_size=5`, `pool_pre_ping=True` (Q1=B). `pool_pre_ping` issues a lightweight liveness check before handing out a pooled connection, so a stale/dropped local Postgres connection is detected and transparently replaced rather than surfacing as a request failure.
- **Fail-closed error handling**: Carried from `nfr-requirements.md` — any unhandled exception (including DB errors) is caught by `GlobalExceptionHandlers` and returns a generic 500; no partial state is exposed to the client (SECURITY-15)
- **Transactional multi-row mutations**: Reset-password (update password + mark token used + revoke all refresh tokens) executes within a single DB transaction — carried from `nfr-requirements.md` Reliability section
- **Broader resiliency (retries, circuit breakers, bulkheads)**: Explicitly **not** applied — Resiliency Baseline extension disabled (local-dev-only scope, no flaky remote dependencies)

## Scalability Patterns
N/A — single local process (NFR-4). No pattern applied.

## Performance Patterns
- Async I/O end-to-end (already established in Application Design) is the sole performance-relevant pattern; no caching layer, no query optimization patterns beyond standard indexed lookups (email, token hashes, token identifiers — see `logical-components.md` for index list)
- No formal latency/throughput targets to design against (Q8=A, NFR Requirements)

## Security Patterns
- **Request correlation**: Middleware generates a UUID per incoming request, reusing an incoming `X-Request-ID` header if the client supplies one; the ID is bound into the logging context (e.g., via a `contextvars`-backed logging filter) so every log line for that request carries it (Q4=A, SECURITY-03)
- **Migration execution**: Alembic migrations are run manually via `alembic upgrade head` as a documented setup step, never automatically by the running app — keeps schema changes deliberate and auditable, avoids a race where multiple app instances (even though only one is expected here) might attempt concurrent auto-migration (Q3=A)
- **Secret management**: Single static `JWT_SECRET` from an environment variable, no rotation support (Q5=A) — appropriate for local-dev scope; if this project ever moves to a shared/production environment, secret rotation would need to be revisited at that time (documented as a known scope boundary, not implemented speculatively)
- **Generic errors, deny-by-default auth, input validation, pinned dependencies**: Carried unchanged from `nfr-requirements.md` — no new pattern needed beyond what's already specified there and in `business-rules.md`

## Logical Components
No health-check endpoint added (Q2=B) — strictly the 7 endpoints from `requirements.md`. See `logical-components.md` for the full list of concrete components this NFR design introduces beyond Application Design's component set (middleware, engine configuration, logging setup).
