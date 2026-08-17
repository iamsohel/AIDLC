## 1. Data model & migration

- [x] 1.1 Add `is_admin: bool` (default `False`) and `deleted_at: datetime | None` (default `None`, tz-aware column per existing `_TZ_COLUMN` convention) to `User` in `app/auth/models.py`
- [x] 1.2 Generate and review the Alembic migration adding both columns with server-compatible defaults
- [x] 1.3 Apply the migration locally and confirm existing auth tests still pass against the updated schema

## 2. Repository layer

- [x] 2.1 Add `UserRepository` methods needed by the new flows: list active users (paginated), update fields, set `deleted_at`, and an email-uniqueness check reusable by both self-service and admin updates

## 3. Authorization

- [x] 3.1 Add `get_current_admin_user` dependency (depends on `get_current_user`, raises 403 if `not user.is_admin`) alongside `app/auth/dependencies.py`
- [x] 3.2 Update `get_current_user` to reject (401, same path as `InvalidOrExpiredTokenError`) when the resolved user has `deleted_at` set

## 4. Auth flow updates

- [x] 4.1 Update `AuthService.signin` to reject credentials for a user with `deleted_at` set, using the same response as invalid credentials
- [x] 4.2 Update `AuthService.refresh_tokens` to reject when the refresh token's owner has `deleted_at` set

## 5. Self-service CRUD (`/users/me`)

- [x] 5.1 Add schemas: `UserProfile` (response), `UserUpdateRequest` (partial: `first_name`, `last_name`, `email`)
- [x] 5.2 Add service logic: get own profile, update own profile (with email-conflict check), deactivate own account (set `deleted_at`)
- [x] 5.3 Add `app/users/router.py` with `GET /users/me`, `PATCH /users/me`, `DELETE /users/me`, all behind `get_current_user`
- [x] 5.4 Mount the router in `app/main.py`

## 6. Admin CRUD (`/admin/users`)

- [x] 6.1 Add schemas: `AdminUserView` (includes `is_admin`, `deleted_at`), `UserListResponse` (paginated)
- [x] 6.2 Add service logic: list active users, get any user by id, update any user (with email-conflict check), deactivate any user
- [x] 6.5 Reject admin `PATCH`/`DELETE` against an already-deactivated target with 409 (`UserAlreadyDeactivatedError`), distinct from the 404 used for a nonexistent id — gap found during review (`_get_active_user` in `UserService`)
- [x] 6.3 Add `app/users/admin_router.py` (or equivalent) with `GET /admin/users`, `GET /admin/users/{id}`, `PATCH /admin/users/{id}`, `DELETE /admin/users/{id}`, all behind `get_current_admin_user`
- [x] 6.4 Mount the router in `app/main.py`

## 7. Tests

- [x] 7.1 Unit tests: service-layer self-service get/update/deactivate, including email-conflict rejection
- [x] 7.2 Unit tests: service-layer admin list/get/update/deactivate, including email-conflict rejection and not-found handling
- [x] 7.3 Integration tests: self-service endpoints — happy path, unauthenticated 401, cross-user isolation (cannot affect another user via `/users/me`)
- [x] 7.4 Integration tests: admin endpoints — happy path, non-admin gets 403 on every admin route, not-found 404
- [x] 7.7 Integration + unit tests: admin `PATCH`/`DELETE` against an already-deactivated user returns 409
- [x] 7.5 Integration tests: deactivated user is rejected at `/auth/signin` and `/auth/refresh`, and cannot use `/users/me` with a token issued before deactivation
- [x] 7.6 Integration test: repeat `DELETE /users/me` on an already-deactivated account returns 401 (same token, now rejected by `get_current_user`)

## 8. Documentation

- [x] 8.1 Update workspace README (or the auth-api plan doc) with the new endpoints and the manual "provision first admin" step
