## Why

The auth API currently lets a user sign up and sign in, but there is no way to view, update, or remove a user account after creation, and no way for an operator to manage the user base at all. A Users CRUD API closes that gap: account holders need to manage their own profile, and admins need to manage the user base (e.g. deactivating accounts).

## What Changes

- Add self-service endpoints so the authenticated user can read, update, and deactivate **their own** account (`GET/PATCH/DELETE /users/me`).
- Add admin endpoints so an admin can list, read, update, and deactivate **any** user account (`GET /admin/users`, `GET/PATCH/DELETE /admin/users/{id}`).
- **BREAKING**: Add `is_admin: bool` (default `False`) and `deleted_at: datetime | None` (default `None`) columns to the `User` table via an Alembic migration.
- Introduce an admin-authorization dependency (checks `is_admin` on the current user) layered on top of the existing `CurrentUserDependency`.
- Deleting a user is a **soft delete**: sets `deleted_at`, does not remove the row. Existing `RefreshToken` / `PasswordResetToken` rows referencing the user are left intact.
- Deactivated (soft-deleted) users are rejected at signin and refresh, and any of their outstanding refresh tokens stop working.
- The first admin account is provisioned out-of-band (e.g. a manual DB update or seed script); this change does not add a "promote to admin" endpoint.

## Capabilities

### New Capabilities
- `user-management`: Self-service (`/users/me`) and admin (`/admin/users`) CRUD over user accounts — list, read, update, soft-delete — including the authorization rules for who can act on which accounts, and the effect of deactivation on authentication.

### Modified Capabilities
(none — no existing `openspec/specs/` capability currently documents signup/signin behavior, so the signin/refresh rejection of deleted users is captured as a requirement under `user-management` rather than as a delta to a pre-existing spec)

## Impact

- **Data model**: `app/auth/models.py` (`User` gains `is_admin`, `deleted_at`); new Alembic migration in `alembic/`.
- **New code**: user CRUD schemas, service logic, and router (self-service + admin), plus an admin-authorization dependency alongside `app/auth/dependencies.py`.
- **Existing code touched**: `AuthService.signin` / `AuthService.refresh_tokens` (reject soft-deleted users), `app/main.py` (mount new router(s)).
- **Tests**: unit + integration coverage for self-service and admin CRUD, authorization boundaries (self vs. other, admin vs. non-admin), and the deleted-user-cannot-authenticate rule.
- **No dependency/infra changes** — reuses the existing FastAPI/SQLModel/Alembic stack and rate-limiter setup.
