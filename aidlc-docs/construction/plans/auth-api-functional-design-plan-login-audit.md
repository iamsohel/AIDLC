# Functional Design Plan — Login Audit Logging (unit: auth-api)

## Plan Steps

- [x] Generate `domain-entities.md` additions — `LoginAuditLog` entity
- [x] Generate `business-rules.md` additions — event capture rules, failure handling, normalization, no-enumeration enforcement
- [x] Generate `business-logic-model.md` additions — signin/logout workflows extended, admin listing workflow
- [x] Validate against `requirements.md` FR-15..FR-17 / NFR-10..NFR-11 and `application-design/` artifacts for this increment

## Questions

### Question 1

Requirements Q1 said audit events cover "signins (success/failure) and logouts" — for logout specifically, should only _successful_ logouts be captured, or also _failed_ logout attempts (invalid/expired token)?

A) Successful logouts only — matches the literal wording ("logouts", not "logout success/failure" the way signin was explicitly split)

B) Both — `LOGOUT_SUCCESS` and `LOGOUT_FAILURE`, mirroring the signin success/failure split for symmetry

X) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2

If persisting the audit record itself fails (e.g. a transient DB error), what should happen to the underlying signin/logout request?

A) Fail open for audit — the signin/logout still succeeds/completes normally; the audit failure is only logged separately, never blocks the primary auth flow

B) Fail closed — if the audit write fails, the whole signin/logout request fails too

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

Should the email stored on an audit record be normalized (lowercase, per BR-1) or the raw value as submitted by the client?

A) Normalized (lowercase) — consistent with how `User.email` itself is stored, makes cross-referencing to real accounts reliable

B) Raw as submitted — preserves exactly what the client sent

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4

Should `GET /admin/audit/logins` support filtering (e.g. by `user_id` or `event_type`), or just plain pagination as FR-16 currently states?

A) Plain pagination only, as written in FR-16 — filtering can be added later if actually needed

B) Add basic filters now (`user_id`, `event_type` query params) — more useful for real security investigation, small added scope

X) Other (please describe after [Answer]: tag below)

[Answer]: A
