# Code Generation Plan — auth-api

**Source of truth for step sequencing**: The Jira task breakdown under Epic `auth-ixora` (SCRUM-15) — 8 Foundation Tasks (SCRUM-16..23) + 21 Subtasks (SCRUM-24..44, 3 per story). This document maps that breakdown onto the AI-DLC Code Generation step categories per the user's explicit direction to drive generation from Jira.

**Workspace root**: `E:\Code\AIDLC2` (per `aidlc-state.md`)
**Code location**: `app/` at workspace root (greenfield single unit), tests in `tests/`, migrations in `alembic/`
**Status workflow used**: To Do → In Progress → Done (GitHub push/PR/"In Review" deferred until `gh auth login` is completed — see audit.md)

## Step Sequence (execution order = Jira dependency order)

### Project Structure Setup
- [ ] Step 1 (SCRUM-16): Project scaffolding & tooling

### Business Logic + Repository + Utilities (Foundation)
- [ ] Step 2 (SCRUM-17): Database models & migrations
- [ ] Step 3 (SCRUM-18): Repository layer
- [ ] Step 4 (SCRUM-19): Core security utilities (password + JWT)
- [ ] Step 5 (SCRUM-21): Rate limiting setup
- [ ] Step 6 (SCRUM-22): CurrentUserDependency

### API Layer + Cross-Cutting (Foundation)
- [ ] Step 7 (SCRUM-20): Middleware, structured logging & app wiring

### Test Infrastructure (Foundation)
- [ ] Step 8 (SCRUM-23): Test infrastructure

### Per-Story Business Logic + API + Tests
- [ ] Step 9 (SCRUM-24): Signup service logic
- [ ] Step 10 (SCRUM-25): Signup router + schemas
- [ ] Step 11 (SCRUM-26): Signup tests
- [ ] Step 12 (SCRUM-27): Signin service logic
- [ ] Step 13 (SCRUM-28): Signin router + schemas
- [ ] Step 14 (SCRUM-29): Signin tests
- [ ] Step 15 (SCRUM-30): Refresh service logic
- [ ] Step 16 (SCRUM-31): Refresh router + schemas
- [ ] Step 17 (SCRUM-32): Refresh tests
- [ ] Step 18 (SCRUM-33): Forgot Password service logic
- [ ] Step 19 (SCRUM-34): Forgot Password router + schemas
- [ ] Step 20 (SCRUM-35): Forgot Password tests
- [x] Step 21 (SCRUM-36): Reset Password service logic
- [x] Step 22 (SCRUM-37): Reset Password router + schemas
- [ ] Step 23 (SCRUM-38): Reset Password tests
- [ ] Step 24 (SCRUM-39): Get Current User service wiring
- [ ] Step 25 (SCRUM-40): Get Current User router + schema
- [ ] Step 26 (SCRUM-41): Get Current User tests
- [ ] Step 27 (SCRUM-42): Logout service logic
- [ ] Step 28 (SCRUM-43): Logout router + schemas
- [ ] Step 29 (SCRUM-44): Logout tests

### Database Migration Scripts
Covered within Step 2 (SCRUM-17) — Alembic init + initial migration.

### Documentation Generation
- [ ] Step 30: README.md (setup, run, test instructions) at workspace root

## Execution Protocol (per step)
1. Transition the corresponding Jira issue to **In Progress**
2. Generate the code for that step
3. Mark the plan checkbox [x]
4. Transition the corresponding Jira issue to **Done**
5. Commit locally with message referencing the Jira key (e.g. `SCRUM-16: project scaffolding`) — push/PR deferred (GitHub not yet authenticated)

## Story Traceability
All 7 stories (US-1..US-7 / SCRUM-8..14) are covered by Steps 9-29 above. See `unit-of-work-story-map.md` for the master mapping.

## Related Changes

### Users CRUD API (openspec change `add-users-crud-api`)
Not part of the Jira-driven step sequence above — planned and implemented via OpenSpec (`openspec/changes/add-users-crud-api/`). Adds:

- **Self-service** (any authenticated user, own account only): `GET /users/me`, `PATCH /users/me`, `DELETE /users/me` (soft-deactivates the account).
- **Admin** (requires `is_admin`): `GET /admin/users` (paginated, active users only), `GET /admin/users/{id}`, `PATCH /admin/users/{id}`, `DELETE /admin/users/{id}` (soft-deactivate any account).
- `User` gained `is_admin: bool` and `deleted_at: datetime | None` columns (Alembic migration `c1f365c64807`).
- Deactivated (`deleted_at` set) accounts are rejected at `/auth/signin`, `/auth/refresh`, and every route behind `get_current_user` — including `/users/me` and `/admin/users/*` themselves.

**Provisioning the first admin** — there is no "promote to admin" endpoint by design (see the change's `design.md` Non-Goals). Set the first admin directly in the database after that user has signed up:

```sql
UPDATE "user" SET is_admin = true WHERE email = 'the-admin@example.com';
```
