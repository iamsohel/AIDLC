# Application Design Plan — Tasks CRUD (Feature Increment)

## Plan Steps

- [x] Generate `components.md` additions — new component(s) with high-level responsibilities
- [x] Generate `component-methods.md` additions — method signatures for new components
- [x] Generate `services.md` additions — orchestration pattern
- [x] Generate `component-dependency.md` additions — dependency/communication relationships
- [x] Update consolidated `application-design.md`
- [x] Validate against `requirements.md` FR-18..FR-22 / NFR-12..NFR-13

## Context Notes

- This project's existing precedent is single-package-per-domain, single-orchestrator-per-concern: `app/auth/` (`AuthService`), `app/users/` (`UserService`), `app/audit/` (`AuditLogService`) — each owns its own repository and business logic directly.
- Every existing authorization check in this codebase is either "any authenticated user" (`get_current_user`) or "admin-only, no resource context needed" (`get_current_admin_user`, a pure router-level dependency). FR-21's assignee-or-admin rule is the first check that needs the _specific resource_ (which task, and who its current assignee is) to decide — that's new to this codebase and needs an explicit placement decision.

## Questions

### Question 1

Where should the new `Task` model/repository/service live?

A) A new `app/tasks/` package — matches the established single-package-per-domain convention (`app/auth/`, `app/users/`, `app/audit/`)

B) Inside the existing `app/users/` package, since tasks reference `User` directly — keeps the FK relationship's two sides physically close

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2

Where should the assignee-or-admin authorization check (FR-21, gating `PATCH`/`DELETE /tasks/{task_id}`) live?

A) Inside `TaskService.update`/`TaskService.delete` — fetch the task, then check `current_user.id == task.assignee_id or current_user.is_admin`, raising an authorization error if neither holds. Matches this project's existing precedent of services owning their own authorization checks (e.g. `AuthService`'s BR-4/BR-12/BR-13 checks), and avoids fetching the task twice.

B) A new FastAPI dependency (e.g. `require_task_assignee_or_admin`) that fetches the task itself and performs the check before the route handler runs, mirroring `get_current_admin_user`'s router-dependency style even though this one needs the path parameter and a DB lookup, unlike the existing pure-role dependencies

X) Other (please describe after [Answer]: tag below)

[Answer]: A
