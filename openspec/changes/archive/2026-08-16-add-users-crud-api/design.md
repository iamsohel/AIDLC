## Context

`app/auth/` currently implements signup/signin/refresh/forgot-password/reset-password. `User` (app/auth/models.py) has no `is_admin` or `deleted_at` column, and there is no concept of roles anywhere in the codebase. Auth flows resolve the current user via `get_current_user` (app/auth/dependencies.py), which decodes the access token and loads the `User` row through `UserRepository`. See proposal.md for the "why"; requirements are in `specs/user-management/spec.md`.

## Goals / Non-Goals

**Goals:**
- Add self-service (`/users/me`) and admin (`/admin/users`) CRUD surfaces that reuse the existing auth/session infrastructure.
- Make deactivation (soft delete) consistently enforced at signin, refresh, and the resolution of `get_current_user`.

**Non-Goals:**
- No endpoint to promote/demote `is_admin` — the first admin is provisioned directly in the database (see proposal.md).
- No full RBAC / multiple roles — `is_admin` is a single boolean, per the proposal's decision.
- No hard delete or data-export/right-to-erasure flow.
- No change to password reset/forgot-password behavior beyond the deactivation check already covered by "cannot authenticate."

## Decisions

**New module `app/users/` rather than extending `app/auth/`.**
Signup/signin/token lifecycle is a distinct concern from profile CRUD. Splitting keeps `app/auth/router.py` from growing two unrelated route groups. `app/users/` will hold `router.py`, `schemas.py`, `service.py`, and `admin_router.py` (or a single router with two prefixes — left to implementation), importing `User`, `UserRepository`, and `get_current_user` from `app/auth/`.
*Alternative considered*: add `/users/me` and `/admin/users` directly to `app/auth/router.py`. Rejected — auth's router is scoped to authentication/session actions per its existing docstring, and mixing in resource CRUD would blur that.

**`is_admin: bool = False` and `deleted_at: datetime | None = None` added directly to `User`.**
Matches the existing model style (plain columns, no separate roles table) and the proposal's explicit choice of a boolean flag over an enum. `deleted_at` follows the same nullable-timestamp pattern already used by `PasswordResetToken.used_at` and `RefreshToken.revoked_at`.

**New `get_current_admin_user` dependency, layered on `get_current_user`.**
```python
async def get_current_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise ForbiddenError(...)
    return user
```
Mirrors the existing dependency-chaining style in `app/auth/dependencies.py`. All `/admin/users/*` routes depend on this instead of `get_current_user`.
*Alternative considered*: a scopes/permissions system. Overkill for a single boolean; deferred until a real second role emerges (see Non-Goals).

**Deactivation enforcement point: `get_current_user`, `AuthService.signin`, `AuthService.refresh_tokens`.**
`get_current_user` raises `InvalidOrExpiredTokenError` (existing exception, existing generic-401 handling) when the loaded user has `deleted_at` set — this alone makes every authenticated route, current and future, reject deactivated users, including `/users/me` itself and the new admin routes, without touching each router. `signin` and `refresh_tokens` need their own explicit check since they run before any token exists to decode.
*Alternative considered*: filter deactivated users out at the repository layer (`UserRepository.get_by_id` excludes soft-deleted rows). Rejected — admin `GET /admin/users/{id}` must still be able to look up a deactivated account (its `deleted_at` is part of the response per the spec), so the exclusion has to live above the repository, not inside it.

**Soft delete implementation: set `deleted_at`; revoke refresh tokens by rejecting on lookup, not by deleting rows.**
`AuthService.refresh_tokens` already loads the token owner; adding the same "loaded user has `deleted_at` set → reject" check there covers "all of that user's outstanding refresh tokens stop working" without an extra bulk-revoke step or schema change to `RefreshToken`.

**Admin list pagination: simple `limit`/`offset` query params, default page size, active users only.**
Consistent with the spec's "excluding deleted users by default" requirement and avoids introducing a new pagination convention this codebase doesn't already have an opinion on.

**Admin GET vs. admin PATCH/DELETE treat a deactivated target id differently.**
`UserService.get_user()` is existence-only (needed for admin read, above). `update_user`/`deactivate_user` route through a separate `_get_active_user()` that additionally rejects a `deleted_at`-set target with `UserAlreadyDeactivatedError` → 409, not silently allowing edits to a deactivated account or treating repeat-deactivation as a no-op. 409 rather than 404 because the id *does* exist — 404 would conflate "no such user" with "user exists but can't be written to right now," which the client needs to distinguish (the first means stop asking; the second doesn't).

**Email-uniqueness conflict handling reuses the existing unique-email pattern from signup.**
`UserRepository` already enforces `email` uniqueness for signup; the same check (query-then-409, or catch the DB unique-constraint violation) is reused for both self-service and admin `PATCH` so there's one email-conflict code path, not two.

## Risks / Trade-offs

- **[Migration adds two non-nullable-with-default columns to a live `user` table]** → Both have server-compatible defaults (`false`, `null`); a single additive Alembic migration, no backfill needed.
- **[`get_current_user` now does an extra `deleted_at` check on every authenticated request]** → Negligible cost: the row is already loaded; it's a field check, not a new query.
- **[Soft-deleted users remain resolvable by id via `UserRepository.get_by_id`]** → Intentional (needed for admin read/audit), but means any *new* authenticated route added later must remember it's protected by `get_current_user`'s deactivation check, not by the repository. Documented here so future additions don't bypass it by querying the repository directly.
- **[No endpoint to promote a user to admin]** → Accepted per proposal; first admin is a manual/ops step. Revisit if a second admin needs onboarding without DB access.

## Migration Plan

1. Alembic migration: add `is_admin BOOLEAN NOT NULL DEFAULT false` and `deleted_at TIMESTAMPTZ NULL` to `user`.
2. Ship `get_current_user` deactivation check and the `signin`/`refresh_tokens` checks in the same deploy as the migration (they depend on the new columns existing).
3. Ship the new `/users/me` and `/admin/users` routes.
4. No rollback complexity beyond the standard Alembic downgrade (drop the two columns); no data migration to reverse since both are additive with defaults.
