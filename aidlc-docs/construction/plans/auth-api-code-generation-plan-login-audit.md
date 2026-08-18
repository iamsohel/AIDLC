# Code Generation Plan — Login Audit Logging (unit: auth-api)

**Type**: Brownfield — modifies/extends existing files where noted, creates new files elsewhere. Never creates `_new`/`_modified` duplicate files.

**Traceability**: FR-15..FR-17, NFR-10..NFR-11 (`requirements.md`), BR-23..BR-28 (`business-rules.md`), Workflow 2 extended + Workflow 10 (`business-logic-model.md`), all `application-design/` and `nfr-design/` artifacts for this increment.

**Workspace root**: `E:\Code\AIDLC2` (per `aidlc-state.md`)

**Jira**: Epic [SCRUM-58](https://devsohel11.atlassian.net/browse/SCRUM-58) "Login Audit Logging", project SCRUM. Tasks SCRUM-59..SCRUM-69 (one per top-level step below). Status flow: To Do → In Progress → Done.

## Scope Decision (2026-08-18, user decision)
`AuthService.logout` / `POST /auth/logout` (FR-7) does not exist yet in the codebase — it remains outstanding under the separate, still-in-progress SCRUM-16..44 auth-api Code Generation work. Per explicit user decision, this increment is **scoped to signin only**:
- `SIGNIN_SUCCESS` / `SIGNIN_FAILURE` audit wiring: built now (this plan)
- `LOGOUT_SUCCESS` / `LOGOUT_FAILURE` audit wiring (Workflow 7 extended, business-logic-model.md): **deferred** — to be picked up once `AuthService.logout`/`POST /auth/logout` itself is built. The `LoginAuditEventType` enum still defines all 4 values now (schema is forward-compatible), but only the signin two are ever emitted by this increment's code.
- `GET /admin/audit/logins` (FR-16) is built now — it will simply show zero `LOGOUT_*` rows until the logout wiring lands later.

---

## Step 1: Data Model & Migration — [SCRUM-59](https://devsohel11.atlassian.net/browse/SCRUM-59)
- [x] 1.1 Create `app/audit/__init__.py`
- [x] 1.2 Create `app/audit/models.py`: `LoginAuditEventType` enum (`SIGNIN_SUCCESS`, `SIGNIN_FAILURE`, `LOGOUT_SUCCESS`, `LOGOUT_FAILURE`) and `LoginAuditLog` SQLModel (id, event_type, email, user_id nullable FK, ip_address, occurred_at) — per `domain-entities.md`
- [x] 1.3 Generate Alembic migration (`alembic revision --autogenerate`) creating the `loginauditlog` table — no index beyond the primary key (NFR Requirements Q3=B)

## Step 2: Repository Layer — [SCRUM-60](https://devsohel11.atlassian.net/browse/SCRUM-60)
- [x] 2.1 Create `app/audit/repository.py`: `LoginAuditLogRepository.create(event_type, email, user_id, ip_address)`, `list_recent(limit, offset)` (ordered `occurred_at` descending, BR-27), `count()`

## Step 3: Service Layer — AuditLogService — [SCRUM-61](https://devsohel11.atlassian.net/browse/SCRUM-61)
- [x] 3.1 Create `app/audit/service.py`: `AuditLogService.record(event_type, email, user_id, ip_address)` — opens its own independent DB session (separate from the caller's `AuthService` session, NFR Requirements Q1=A), awaited inline by the caller (NFR Design Q1=A), single retry with a fresh session on failure before giving up and logging separately (NFR Design Q2=A, BR-24), never re-raises. Also emits the structured log line (FR-17) — reuses the existing per-request `request_id` automatically (no new correlation mechanism)
- [x] 3.2 `AuditLogService.list_events(limit, offset) -> tuple[list[LoginAuditLog], int]` for the admin endpoint (FR-16)

## Step 4: Schemas — [SCRUM-62](https://devsohel11.atlassian.net/browse/SCRUM-62)
- [x] 4.1 Create `app/audit/schemas.py`: `LoginAuditLogView` (event_type, email, user_id nullable, ip_address, occurred_at), `LoginAuditLogListResponse` (items + pagination metadata, matching `UserListResponse`'s convention)

## Step 5: API Layer — Admin Router — [SCRUM-63](https://devsohel11.atlassian.net/browse/SCRUM-63)
- [x] 5.1 Create `app/audit/router.py`: `GET /admin/audit/logins` — `get_current_admin_user`-gated (SECURITY-08), `limit`/`offset` query params only, no filters (BR-27)

## Step 6: Wiring — [SCRUM-64](https://devsohel11.atlassian.net/browse/SCRUM-64)
- [x] 6.1 Register the audit router in `app/main.py` (`include_router`)

## Step 7: AuthService.signin — extended — [SCRUM-65](https://devsohel11.atlassian.net/browse/SCRUM-65)
- [x] 7.1 Extend `app/auth/service.py` `AuthService.signin` to accept `ip_address: str`
- [x] 7.2 On the failure path (unknown email OR wrong password OR soft-deleted user), call `AuditLogService.record(SIGNIN_FAILURE, normalized_email, user_id_or_None, ip_address)` before raising `InvalidCredentialsError` — `user_id` populated only when the email matched a real account (BR-26)
- [x] 7.3 On the success path, after committing the new `RefreshToken`, call `AuditLogService.record(SIGNIN_SUCCESS, normalized_email, user.id, ip_address)`

## Step 8: AuthRouter.signin — extended — [SCRUM-66](https://devsohel11.atlassian.net/browse/SCRUM-66)
- [x] 8.1 Extend `app/auth/router.py` `signin` handler to extract `ip_address` via the existing `get_remote_address` (already imported for rate limiting) and pass it into `service.signin(...)`

## Step 9: Business Logic Unit Tests — [SCRUM-67](https://devsohel11.atlassian.net/browse/SCRUM-67)
- [x] 9.1 `tests/audit/test_audit_log_service.py`: `AuditLogService.record` — correct `user_id` population per BR-26 (known account/unknown email/wrong password), fail-open behavior when the DB write raises (BR-24), single-retry-then-give-up behavior (NFR Design Q2=A), structured log line emitted on success and on failure
- [x] 9.2 `tests/audit/test_login_audit_repository.py`: `create`/`list_recent` (descending order)/`count` against the test DB

## Step 10: API Layer Integration Tests — [SCRUM-68](https://devsohel11.atlassian.net/browse/SCRUM-68)
- [x] 10.1 Extend `tests/auth/test_signin.py`: successful signin writes a `SIGNIN_SUCCESS` row with correct `user_id`/`ip_address`; failed signin (unknown email) writes `SIGNIN_FAILURE` with `user_id IS NULL`; failed signin (wrong password, known email) writes `SIGNIN_FAILURE` with `user_id` populated (BR-26) — HTTP response shape/status unchanged in all cases (BR-4 preserved)
- [x] 10.2 Create `tests/audit/test_admin_audit_router.py`: `GET /admin/audit/logins` pagination, admin-only access (403/401 for non-admin/unauthenticated), response shape

## Step 11: Documentation — [SCRUM-69](https://devsohel11.atlassian.net/browse/SCRUM-69)
- [x] 11.1 Create `aidlc-docs/construction/auth-api/code/login-audit-summary.md` — summary of files created/modified for this increment, explicitly noting the logout-wiring deferral

---

## Out of Scope (explicitly not built in this increment)
- `LOGOUT_SUCCESS`/`LOGOUT_FAILURE` audit wiring — deferred until `AuthService.logout`/`POST /auth/logout` (FR-7) itself exists
- Filtering on `GET /admin/audit/logins` (BR-27 — plain pagination only)
- Any index on `LoginAuditLog` beyond the primary key (NFR Requirements Q3=B)
