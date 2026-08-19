# Build Instructions

**Scope note**: This file currently documents the build for the **Birthday Wish Email** increment only. The broader `auth-api` unit's original code generation (SCRUM-16..44) is still in progress as of this writing — its build instructions will be appended here once that work reaches this stage.

## Prerequisites
- **Build Tool**: `uv` (Python 3.12, `pyproject.toml` + `uv.lock`)
- **Dependencies**: see `pyproject.toml` — this increment added `aiosmtplib`, `apscheduler`
- **Environment Variables**: `DATABASE_URL`, `JWT_SECRET`, plus (new for this increment, hard startup requirements) `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS` — see `.env.example`
- **System Requirements**: PostgreSQL reachable at `DATABASE_URL`; an SMTP server reachable at `SMTP_HOST`/`SMTP_PORT` (a local dev catcher like Mailhog/Mailpit on port 1025 is sufficient for local dev — no real email needs to actually leave the machine)

## Build Steps

### 1. Install Dependencies
```bash
uv sync
```

### 2. Configure Environment
```bash
cp .env.example .env
# edit .env: set DATABASE_URL, JWT_SECRET, and the new SMTP_* values
```
The app **fails to start** if any `SMTP_*` required variable is missing (fail-fast, NFR Requirements Clarification Q1=B) — this is a deliberate design decision, not a bug.

### 3. Apply Database Migrations
```bash
uv run alembic upgrade head
```
This increment's migration: `alembic/versions/a3f9c2d81b47_add_birthday_fields_to_user.py` (adds `date_of_birth`, `last_birthday_email_sent_at`, and an index on `date_of_birth` to `user`).

### 4. Run the App
```bash
uv run uvicorn app.main:app --reload
```

### Verify Build Success
- **Expected Output**: Uvicorn starts without raising `RuntimeError: Missing required environment variable`; log line `"BirthdayScheduler started (daily 00:00 Asia/Dhaka)"` appears at startup.
- **Build Artifacts**: None beyond the installed virtual environment (`.venv`) — this is an interpreted Python app, no compiled binary.

## Troubleshooting

### App Fails to Start with "Missing required environment variable: SMTP_HOST" (or similar)
- **Cause**: SMTP is a hard startup dependency for this increment (Clarification Q1=B)
- **Solution**: Set all `SMTP_*` variables in `.env`, even to a local dev SMTP catcher's values if you don't need real delivery yet

### Migration Fails with "relation \"user\" already exists" or Similar
- **Cause**: A pre-existing database (e.g. the test DB) may have been created directly from `SQLModel.metadata.create_all` rather than via Alembic, so it has no `alembic_version` row
- **Solution**: `alembic stamp <previous-head-revision>` before `alembic upgrade head`, or drop and recreate the database and let `create_all`/migrations run from scratch

---

## Feature Increment: Login Audit Logging (added 2026-08-18)

**Scope note**: Signin only — `LOGOUT_SUCCESS`/`LOGOUT_FAILURE` audit wiring is deferred until `AuthService.logout`/`POST /auth/logout` (FR-7) itself exists (see `aidlc-docs/construction/auth-api/code/login-audit-summary.md`).

No new dependencies, environment variables, or system requirements — this increment reuses the existing DB connection and structured logging.

### Additional Migration
```bash
uv run alembic upgrade head
```
Applies `alembic/versions/8ebd01839181_add_login_audit_log_table.py` (creates `loginauditlog`, no index beyond the primary key).

### Verify Build Success (addition)
No new startup log line — the audit subsystem has no scheduler/background process of its own; it activates per-request as part of the existing signin flow.

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

No new dependencies, environment variables, or system requirements — reuses the existing DB connection, authentication, and exception-handling infrastructure.

### Additional Migration
```bash
uv run alembic upgrade head
```
Applies `alembic/versions/1b1a7b4cbb16_add_task_table.py` (creates `task` with a FK to `user.id`, no index beyond the FK/PK).

### Verify Build Success (addition)
No new startup log line — `/tasks` activates per-request like every other router, no scheduler/background process of its own.
