# Tech Stack Decisions — auth-api

| Concern | Decision | Rationale |
|---|---|---|
| **Language/runtime** | Python 3.12 | Q1=B — current stable, good async performance characteristics |
| **Dependency management** | `uv` (`pyproject.toml` + `uv.lock`) | Q2=C — fast, reproducible lock file satisfies SECURITY-10's pinned-dependency requirement |
| **Web framework** | FastAPI | Committed in original requirements.md intent |
| **ASGI server** | `uvicorn` | NFR-4 |
| **JWT** | `python-jose[cryptography]` | Q3=B — broader JOSE support; used for HS256 issuance/validation of access + refresh tokens (BR-6) |
| **ORM / DB layer** | SQLModel (built on SQLAlchemy 2.0, Pydantic-integrated) | Q4=B — single model definition serves both DB schema and (where appropriate) API validation, reducing duplication between `models.py` and `schemas.py` |
| **DB driver** | `asyncpg` | Q4=B — matches the fully-async architecture (Application Design Q5) |
| **Migrations** | Alembic | Q4=B — standard companion to SQLAlchemy/SQLModel |
| **Password hashing** | `passlib[bcrypt]`, with `bcrypt` pinned to `>=4.0.1,<4.1.0` | Q5=B — wrapper simplifies future algorithm migration if the bcrypt work factor or algorithm ever needs to change. **Discovered during Code Generation (SCRUM-19)**: passlib 1.7.4 (unmaintained since 2020) breaks on `bcrypt>=4.1` (`module 'bcrypt' has no attribute '__about__'`); pinned bcrypt below that line for compatibility rather than reopening this NFR decision |
| **Rate limiting** | `slowapi` (in-memory backend) | Q6=A — no Redis dependency needed for a single local-dev process; applied to `/auth/signin`, `/auth/forgot-password` (BR-14), and `/auth/signup` (BR-16) |
| **Structured logging** | Python `logging` module + JSON formatter + request-ID filter/middleware | Q7=A — no extra dependency; satisfies SECURITY-03 |
| **Testing — unit/integration** | `pytest` + `pytest-asyncio` + `httpx.AsyncClient` (ASGI transport) | Standard for async FastAPI apps (NFR-5); not treated as an open question |
| **Testing — property-based** | `Hypothesis` | Already committed (NFR-PBT, PBT-09) |
| **Database** | PostgreSQL | NFR-1 |

## Dependency List (initial, for `pyproject.toml`)
- `fastapi`
- `uvicorn[standard]`
- `sqlmodel`
- `asyncpg`
- `alembic`
- `python-jose[cryptography]`
- `passlib[bcrypt]`
- `slowapi`
- `pydantic[email]` (for `EmailStr` validation)
- `python-dotenv` (env var / `.env` loading, NFR-4)

**Dev/test-only dependencies**:
- `pytest`
- `pytest-asyncio`
- `httpx`
- `hypothesis`

All versions to be pinned exactly in `uv.lock` at Code Generation time (SECURITY-10).

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

| Concern | Decision | Rationale |
|---|---|---|
| **SMTP client** | `aiosmtplib` | Q1=A — native async SMTP client, fits the project's fully-async architecture directly; no threadpool offload needed (unlike bcrypt) |
| **Scheduler** | `APScheduler` (`AsyncIOScheduler`, cron trigger) | Q2=A — mature, widely used, handles timezone-aware cron scheduling (Asia/Dhaka, `hour=0, minute=0`) natively without custom loop/sleep logic |
| **Timezone resolution** | stdlib `zoneinfo` | Already available (Python 3.12 committed in original tech-stack-decisions.md) — no new dependency |
| **SMTP config validation** | Fail-fast at app startup if `SMTP_HOST`/`SMTP_PORT`/`SMTP_USERNAME`/`SMTP_PASSWORD`/`SMTP_FROM_ADDRESS` are incomplete | Clarification Q1=B — SMTP is treated as a hard required dependency, same tier as the DB connection string; the app will not start in an environment missing SMTP config, rather than silently degrading |

### Dependency List Additions (for `pyproject.toml`)
- `aiosmtplib`
- `apscheduler`

All versions to be pinned exactly in `uv.lock` at Code Generation time (SECURITY-10), consistent with the rest of the project.

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

| Concern | Decision | Rationale |
|---|---|---|
| **Audit persistence** | Existing async SQLAlchemy/SQLModel session pattern (`db.py`), no new library | No new query/persistence need beyond what `asyncpg`/SQLModel already provide — `LoginAuditLogRepository` follows the same shape as `UserRepository` |
| **Audit write isolation** | Independent DB session/transaction per audit write, separate from the primary signin/logout session | Q1=A — required to actually guarantee BR-24's fail-open behavior; a shared transaction would let an audit failure roll back the primary action |
| **Audit structured logging** | Existing `app/logging_config.py` JSON logger + `request_id_var` | Q1 (NFR Requirements context) — no new dependency; reuses SECURITY-03-compliant logging already in place |
| **IP address resolution** | Direct connection address only (`request.client.host`), no `X-Forwarded-For` trust | Q2=A — matches NFR-4's no-reverse-proxy deployment scope |
| **`LoginAuditLog` indexing** | No additional index beyond the primary key | Q3=B — local-dev/demo scale (NFR-4); revisit if scope changes |

### Dependency List Additions (for `pyproject.toml`)
None — this increment introduces no new third-party dependency.

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

| Concern | Decision | Rationale |
|---|---|---|
| **Persistence** | Existing async SQLAlchemy/SQLModel session pattern (`db.py`), no new library | `TaskRepository` follows the same shape as `UserRepository`/`LoginAuditLogRepository` |
| **`assignee_id` indexing** | No additional index beyond the FK constraint itself | Q1=B — local-dev/demo scale (NFR-4); revisit if scope changes |
| **Rate limiting** | None on `/tasks` endpoints | Q2=A — all endpoints require authentication, so BR-16's anonymous-bot-abuse rationale for `/auth/signup` doesn't apply |
| **Authorization pattern** | `get_current_user` (existing dependency) for authentication on all routes; assignee-or-admin check implemented inside `TaskService`, not a new dependency | Application Design Q2=A |

### Dependency List Additions (for `pyproject.toml`)
None — this increment introduces no new third-party dependency.
