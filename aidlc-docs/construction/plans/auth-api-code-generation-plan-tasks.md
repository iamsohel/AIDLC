# Code Generation Plan — Tasks CRUD (unit: auth-api)

**Type**: Brownfield — creates a new `app/tasks/` package, extends the existing shared `app/auth/exceptions.py`/`exception_handlers.py`, no other existing files modified beyond `app/main.py` wiring.

**Traceability**: FR-18..FR-22, NFR-12..NFR-13 (`requirements.md`), BR-29..BR-35 (`business-rules.md`), Workflows 11-15 (`business-logic-model.md`), all `application-design/` and `nfr-design/` artifacts for this increment.

**Workspace root**: `E:\Code\AIDLC2` (per `aidlc-state.md`)

**Jira**: Epic [SCRUM-70](https://devsohel11.atlassian.net/browse/SCRUM-70) "Tasks CRUD", project SCRUM. Tasks SCRUM-71..SCRUM-80 (one per top-level step below). Status flow: To Do → In Progress → Done.

---

## Step 1: Data Model & Migration — [SCRUM-71](https://devsohel11.atlassian.net/browse/SCRUM-71)
- [x] 1.1 Create `app/tasks/__init__.py`
- [x] 1.2 Create `app/tasks/models.py`: `TaskStatus` enum (`TODO`, `IN_PROGRESS`, `DONE`, `CANCELLED`) and `Task` SQLModel (id, name, description nullable, status, start_date, end_date, assignee_id FK → `User.id`, created_at, updated_at) — per `domain-entities.md`
- [x] 1.3 Generate Alembic migration (`alembic revision --autogenerate`) creating the `task` table with the FK constraint — no index beyond the FK/PK (NFR Requirements Q1=B)

## Step 2: Domain Exceptions (extends existing shared module) — [SCRUM-72](https://devsohel11.atlassian.net/browse/SCRUM-72)
- [x] 2.1 Add `TaskNotFoundError`, `InvalidAssigneeError`, `InvalidDateRangeError` to `app/auth/exceptions.py` (deriving from `AuthError`) — reuse the existing `ForbiddenError` for the assignee-or-admin authorization failure, no new type
- [x] 2.2 Register the 3 new exception types in `_STATUS_BY_EXCEPTION`/`_GENERIC_MESSAGE_BY_EXCEPTION` in `app/auth/exception_handlers.py`: `TaskNotFoundError` → 404, `InvalidAssigneeError`/`InvalidDateRangeError` → 422

## Step 3: Repository Layer — [SCRUM-73](https://devsohel11.atlassian.net/browse/SCRUM-73)
- [x] 3.1 Create `app/tasks/repository.py`: `TaskRepository.create(...)`, `get_by_id(task_id)`, `list_paginated(limit, offset)`, `count()`, `update(task_id, **fields)`, `delete(task_id)` (hard delete)

## Step 4: Service Layer — [SCRUM-74](https://devsohel11.atlassian.net/browse/SCRUM-74)
- [x] 4.1 Create `app/tasks/service.py`: `TaskService.create` (validate assignee via `UserRepository`, validate date range, persist), `list`, `get` (raise `TaskNotFoundError`), `update` (fetch → not-found check → assignee-or-admin check via `ForbiddenError` → re-validate only changed fields → persist), `delete` (fetch → not-found check → assignee-or-admin check → hard delete)

## Step 5: Schemas — [SCRUM-75](https://devsohel11.atlassian.net/browse/SCRUM-75)
- [x] 5.1 Create `app/tasks/schemas.py`: `TaskCreateRequest` (all required except description), `TaskUpdateRequest` (all fields optional, partial-update semantics per BR-33), `TaskView`, `TaskListResponse` (matching `UserListResponse`/`LoginAuditLogListResponse` convention)

## Step 6: API Layer — [SCRUM-76](https://devsohel11.atlassian.net/browse/SCRUM-76)
- [x] 6.1 Create `app/tasks/router.py`: `POST /tasks`, `GET /tasks`, `GET /tasks/{task_id}`, `PATCH /tasks/{task_id}`, `DELETE /tasks/{task_id}` — all gated by the existing `get_current_user` dependency, no additional router-level check (assignee-or-admin lives in `TaskService`, Application Design Q2=A)

## Step 7: Wiring — [SCRUM-77](https://devsohel11.atlassian.net/browse/SCRUM-77)
- [x] 7.1 Register the tasks router in `app/main.py` (`include_router`)

## Step 8: Business Logic Unit Tests — [SCRUM-78](https://devsohel11.atlassian.net/browse/SCRUM-78)
- [x] 8.1 `tests/tasks/test_task_service.py`: assignee validation (unknown/deleted assignee rejected on create and on update-that-changes-assignee), date-range validation (create and update, including partial-update merge with the existing record), authorization matrix for update/delete (assignee succeeds, admin succeeds, neither fails with `ForbiddenError`, not-found takes precedence over authorization for a missing task)
- [x] 8.2 `tests/tasks/test_task_repository.py`: create/get_by_id/list_paginated/count/update/delete against the test DB

## Step 9: API Layer Integration Tests — [SCRUM-79](https://devsohel11.atlassian.net/browse/SCRUM-79)
- [x] 9.1 `tests/tasks/test_task_router.py`: all 5 endpoints — happy path, validation failures (bad status, bad date range, unknown assignee), not-found (get/update/delete), authorization failure (update/delete by neither assignee nor admin), pagination (`limit`/`offset`), unauthenticated access rejected (401) on every route

## Step 10: Documentation — [SCRUM-80](https://devsohel11.atlassian.net/browse/SCRUM-80)
- [x] 10.1 Create `aidlc-docs/construction/auth-api/code/tasks-summary.md` — summary of files created/modified for this increment

---

## Out of Scope (explicitly not built)
- Filtering on `GET /tasks` (Requirements Q5=A — plain pagination only)
- Any index on `Task.assignee_id` beyond the FK constraint (NFR Requirements Q1=B)
- Rate limiting on any `/tasks` endpoint (NFR Requirements Q2=A)
- Soft delete on `Task` (FR-21 — hard delete only)
