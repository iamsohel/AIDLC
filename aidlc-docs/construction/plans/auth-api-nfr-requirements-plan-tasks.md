# NFR Requirements Plan — Tasks CRUD (unit: auth-api)

## Plan Steps

- [x] Generate `nfr-requirements.md` additions — indexing, rate limiting (or explicit absence), security/authorization carried from Functional Design
- [x] Generate `tech-stack-decisions.md` additions — expected: no new dependencies (reuses existing FastAPI/SQLModel/Pydantic stack), documented explicitly
- [x] Validate against `application-design/` (TaskRouter, TaskService, TaskRepository) and `functional-design/` (BR-29..BR-35) for this increment

## Context Notes

- No new third-party dependency is anticipated — `TaskRepository` reuses the existing async SQLAlchemy session pattern; `TaskRouter` reuses `get_current_user`; validation reuses Pydantic.
- Performance/Scalability/Availability remain N/A project-wide (local-dev/demo scope, inherited from the base `nfr-requirements.md`) — not reopened here.

## Questions

### Question 1 (Performance / Indexing)

`assignee_id` is a foreign key that will commonly be the natural way to look up "my tasks" even though FR-20 doesn't require filtering yet. Should the `Task` table have an index on `assignee_id`?

A) Add a plain B-tree index on `assignee_id` — standard practice for a frequently-queried FK, and cheap to add now before any data exists

B) No new index — rely on a full table scan for now, consistent with this project's local-dev/demo scale and "no formal throughput target" stance (same reasoning used for `date_of_birth` in Birthday Wish Email and for `LoginAuditLog` — both ended up with no additional index)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2 (Security / Rate Limiting)

Should `POST /tasks` (task creation) be rate-limited, similar to how `/auth/signup` is rate-limited per-IP (BR-16) to mitigate bulk-abuse?

A) No rate limiting — task creation requires authentication (unlike anonymous signup), so there's no anonymous-bot-abuse vector to mitigate; a normal authenticated CRUD operation, same as `PATCH`/`DELETE /users/{id}` today (also unthrottled)

B) Add a per-account rate limit on `POST /tasks`, mirroring the signin/forgot-password per-account pattern (BR-14), as a defensive measure against a single account spamming task creation

X) Other (please describe after [Answer]: tag below)

[Answer]: A
