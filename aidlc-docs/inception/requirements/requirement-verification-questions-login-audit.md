# Requirements Clarification Questions — Login Audit Logging Feature

Please answer each question by filling in the letter choice after the `[Answer]:` tag. If none of the options match, choose the last option (Other) and describe your preference. Let me know when you're done.

## Question 1

What should count as an auditable "login" event?

A) Successful signins only (`POST /auth/signin` succeeds)

B) Successful signins AND failed signin attempts (invalid credentials) — useful for detecting brute-force/enumeration attempts

C) Successful signins, failed attempts, AND logouts (full session lifecycle)

X) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question 2

Where should the audit record live?

A) A new database table (e.g. `LoginAuditLog`) — persisted, queryable, survives log rotation

B) Structured log lines only (extends the existing JSON logging already in place) — no new DB table, relies on log aggregation/search for querying

C) Both — DB table as the source of truth, plus a structured log line for real-time visibility

X) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question 3

Which fields should each audit record capture?

A) User id/email, timestamp, and outcome (success/failure) only

B) A) plus the client IP address

C) B) plus the User-Agent header

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 4

How should the audit trail be accessed/reviewed?

A) No new endpoint — query the DB table directly (or search structured logs) as an operational/manual task

B) A new admin-only endpoint (e.g. `GET /admin/audit/logins`) to list/filter login events, reusing the existing admin authorization pattern

X) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 5

For a failed-login record (if Q1 = B or C), what should be captured as the failure reason?

A) A generic "invalid credentials" marker only — matches BR-4's existing no-enumeration behavior, avoids recording which part (email vs password) was wrong

B) No distinction needed — just record that a failure occurred, no reason field at all

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6

Should audit records ever be deleted or is retention indefinite?

A) Indefinite retention — no cleanup logic in this scope (matches the project's overall local-dev/demo scope, no Resiliency/ops tooling)

B) A time-based retention policy (e.g. delete records older than N days) — requires a scheduled cleanup job

X) Other (please describe after [Answer]: tag below)

[Answer]: A
