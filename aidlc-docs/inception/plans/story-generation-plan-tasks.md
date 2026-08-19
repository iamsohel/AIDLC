# Story Generation Plan — Tasks CRUD

**Assessment**: See `user-stories-assessment-tasks.md` — Execute User Stories: Yes.

## Plan Steps

- [x] Generate `personas.md` additions — per Q1 below (Answer: A — no new personas)
- [x] Generate `stories.md` additions — US-8..US-12, one story per endpoint (Answer to Q2: A — 5 stories), Given/When/Then acceptance criteria, matching the existing `stories.md` format/conventions exactly
- [x] Include a traceability table mapping each new story to FR-18..FR-22
- [x] Update `personas.md`'s Persona-to-Story Mapping table

## Story Breakdown Approach (proposed, per Q2 below)

Feature-Based — one story per capability (Create Task, List/View Tasks, Update Task, Delete Task) — matching the existing `stories.md` precedent (one story per endpoint/capability) rather than switching approaches mid-project.

## Acceptance Criteria Format

Given/When/Then, bundling happy path and edge cases within each story — same convention already established in `stories.md` (not re-asking this, since the precedent is unambiguous and this project has only ever used this one format).

## Questions

### Question 1 (Personas)

This is the first increment where a non-admin role (task assignee) gets elevated permissions (update/delete) distinct from a plain authenticated user, and the first increment overall where "Administrator" becomes user-story-relevant (the existing `/admin/users` and `/admin/audit/logins` endpoints were built in increments that skipped User Stories, so no Administrator persona exists yet). How should personas be organized for this increment?

A) Reuse the existing single "Account Holder" persona for everything (create/read/update/delete) — the role distinctions (assignee-or-admin for mutation) are captured only in each story's acceptance criteria, not as separate personas

B) Add a new "Administrator" persona (for the assignee-or-admin admin case) but keep "Account Holder" for everyone else, including the assignee role — assignee-specific behavior stays in acceptance criteria

C) Add two new personas: "Task Assignee" (elevated mutation rights on tasks assigned to them) and "Administrator" (elevated mutation rights on any task) — "Account Holder" remains the base persona for create/read

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2 (Breakdown Approach)

Should the 5 CRUD-related endpoints (`POST /tasks`, `GET /tasks`, `GET /tasks/{id}`, `PATCH /tasks/{id}`, `DELETE /tasks/{id}`) become one story per endpoint (5 stories), or should listing and single-item retrieval be combined into one story since they're both plain reads with no role distinction?

A) One story per endpoint (5 stories total) — most granular, mirrors the original auth-api's one-story-per-endpoint precedent exactly

B) Combine `GET /tasks` and `GET /tasks/{id}` into a single "View Tasks" story (4 stories total: Create, View, Update, Delete) — both are unrestricted reads with identical authorization, so splitting them adds little

X) Other (please describe after [Answer]: tag below)

[Answer]: A
