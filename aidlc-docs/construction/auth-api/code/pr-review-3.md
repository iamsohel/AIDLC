# PR #3 Review — Tasks CRUD

Scope: Reviewed `git diff origin/feature/login-audit-logging...origin/feature/tasks-crud` (app/tasks/*, alembic migration, app/auth/exceptions.py & exception_handlers.py, app/main.py, tests/tasks/*) against FR-18..FR-22/NFR-12..NFR-13, BR-29..BR-35, domain-entities.md, and the application/NFR design docs.

## Findings

- **[Medium]** `app/tasks/schemas.py:14,23` — `TaskCreateRequest.name`/`TaskUpdateRequest.name` use `Field(min_length=1, ...)` with no whitespace trimming, so a whitespace-only name (e.g. `"   "`) passes validation and gets stored, violating BR-29's "non-empty after trimming" rule — add `str_strip_whitespace=True` (model_config) or a `field_validator` that strips before the length check.
- **[Low]** `tests/tasks/` — no test exercises BR-29's trim-then-reject-empty rule (whitespace-only `name`), and no test exercises BR-35 (task with a since-soft-deleted assignee still reads/updates-by-admin normally without re-validating the stale `assignee_id`) — both documented rules are currently unverified by the suite.
- **[Low]** `aidlc-docs/construction/auth-api/code/tasks-summary.md:14` — states "12 tests"/"15 tests" for `test_task_service.py`/`test_task_router.py`, but the files actually contain 13 and 14 test functions respectively — update the summary counts to match.
- **[Low]** `aidlc-docs/inception/application-design/component-methods.md` (TaskService.create signature: `create(current_user: User, name, ...)`) vs. `app/tasks/service.py:45` (`create(self, name, description, status, start_date, end_date, assignee_id)`, no `current_user` param) — the design doc's documented signature doesn't match the implemented one (harmless here since `create` needs no authorization check, but worth reconciling the doc).

## Verdict
4 findings requiring resolution before merge

## Resolution (2026-08-19)
- **[Medium]** Fixed — added `model_config = {"str_strip_whitespace": True}` to `TaskCreateRequest`/`TaskUpdateRequest`, so a whitespace-only `name` is stripped to empty before the `min_length=1` check and correctly rejected.
- **[Low]** Fixed — added `test_create_task_whitespace_only_name_returns_422` (`tests/tasks/test_task_router.py`) and `test_task_with_since_deleted_assignee_still_reads_and_admin_updates_normally` (`tests/tasks/test_task_service.py`).
- **[Low]** Fixed — corrected `tasks-summary.md`'s test counts (14 service tests, 15 router tests, after this fix).
- **[Low]** Fixed — corrected `component-methods.md`'s documented `TaskService.create` signature to drop the nonexistent `current_user` param and note why (`create` has no authorization check).

Full suite after fixes: 136/136 passing.
