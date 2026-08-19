# Requirements Clarification Questions — Tasks CRUD Feature

Please answer each question by filling in the letter choice after the `[Answer]:` tag. If none of the options match, choose the last option (Other) and describe your preference. Let me know when you're done.

## Question 1

What values should the `status` field allow?

A) Three fixed values: `TODO`, `IN_PROGRESS`, `DONE`

B) Four fixed values: `TODO`, `IN_PROGRESS`, `DONE`, `CANCELLED`

C) Free-text string, no fixed set

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 2

Who can perform CRUD operations on a task?

A) Any authenticated user can create/read/update/delete any task (no per-task ownership restriction, same trust level as the existing `/users/me` self-service model)

B) Any authenticated user can create a task; only the assignee or an admin can update/delete it; any authenticated user can read any task

C) Admin-only for all task CRUD operations (no self-service task creation)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 3

Is `assignee` required when creating a task, and must it always reference an existing user?

A) Required at creation — every task must have exactly one assignee, and the assignee must be an existing, non-deleted user (validated, rejected if not)

B) Optional — a task can be created unassigned (`assignee_id IS NULL`) and assigned later via update

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4

What validation applies to `start_date`/`end_date`?

A) Both required; `end_date` must be on or after `start_date`

B) Both optional (either or both may be null); if both are present, `end_date` must be on or after `start_date`

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5

Should `GET` listing support filtering (e.g. by `assignee_id`/`status`) and pagination, or just plain pagination?

A) Plain pagination only (`limit`/`offset`), same convention as the existing `GET /admin/users` — filtering can be added later if needed

B) Pagination plus basic filters now (`assignee_id`, `status` query params) — more useful for a real task list

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6

Should task deletion be a hard delete (row removed) or a soft delete (matching the existing `User.deleted_at` pattern)?

A) Hard delete — `DELETE` removes the row permanently

B) Soft delete — `DELETE` sets a `deleted_at` timestamp; deleted tasks are excluded from listings but the row is retained

X) Other (please describe after [Answer]: tag below)

[Answer]: A
