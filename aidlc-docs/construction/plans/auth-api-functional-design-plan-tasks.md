# Functional Design Plan — Tasks CRUD (unit: auth-api)

## Plan Steps

- [x] Generate `domain-entities.md` additions — `Task` entity, `TaskStatus` enum
- [x] Generate `business-rules.md` additions — field validation, assignee validation, read access, mutation authorization, partial-update semantics, hard delete, deleted-assignee handling
- [x] Generate `business-logic-model.md` additions — Workflows for Create/List/Get/Update/Delete Task
- [x] Validate against `requirements.md` FR-18..FR-22 / NFR-12..NFR-13 and `application-design/` artifacts for this increment

## No New Questions This Stage

Every open design decision for this increment was already resolved at Requirements Analysis (field requiredness, status enum values, assignee-or-admin authorization model, hard delete, date validation, plain pagination) and Application Design (package location, where the authorization check lives). Functional Design's job here is to make those decisions concrete as domain entities, business rules, and workflows — no new ambiguity was found that needs a user decision. One point worth noting as a design consequence (not a new decision): if a task's assignee is later soft-deleted via the existing user-deactivation flow, the task record itself is not automatically modified or reassigned — the deleted user simply can no longer authenticate to exercise assignee rights (existing `deleted_at` check in `get_current_user`), while an admin retains full mutation rights on that task regardless. This falls out of existing, already-decided behavior rather than requiring a new choice.
