# NFR Design Plan — Login Audit Logging (unit: auth-api)

## Plan Steps

- [x] Generate `nfr-design-patterns.md` additions — concurrency/resilience pattern for the independent audit-write session, observability pattern for the dual-recording log line
- [x] Generate `logical-components.md` additions — `AuditLogService`'s independent session component, no new index (carried from NFR Requirements Q3=B)
- [x] Validate against `nfr-requirements.md` (this increment's Security/Reliability/Maintainability additions) and `functional-design/` (BR-23..BR-28)

## Context Notes

- NFR Requirements already settled: audit writes use an independent DB session/transaction (Q1=A), IP is direct-connection-only (Q2=A), no new index (Q3=B). This stage designs the concrete _mechanism_ for the independent-session write and its failure handling — the parts NFR Requirements didn't pin down.
- The audit log line (FR-17) is emitted from inside the same request-handling code path as the existing signin/logout HTTP endpoints, so it automatically inherits the existing per-request `request_id` via the already-bound `contextvars`-based logging filter — no new correlation-ID mechanism is needed here (unlike the Birthday job, which had no HTTP request to anchor to).

## Questions

### Question 1 (Concurrency / Resilience Pattern)

BR-24's independent-session audit write (NFR Requirements Q1=A) still needs an execution model: should the request handler `await` that write before returning its response, or fire it as a non-blocking background task?

A) Awaited inline — the independent-session write is awaited (but its exceptions are caught locally, per BR-24) before the signin/logout response is returned; adds a small amount of latency (one extra INSERT) but guarantees the audit row exists by the time the caller gets a response

B) Fire-and-forget background task — scheduled via `asyncio.create_task`, the response returns immediately without waiting for the write to finish; zero added latency, but a write that's still in flight at process shutdown could be lost (rare, but a real edge case for FR-15's "exactly one audit record" guarantee)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2 (Resilience Pattern)

If the independent-session audit write itself fails (e.g. a transient DB error), should `AuditLogService.record` attempt one retry before giving up and logging the failure (per BR-24), or give up immediately?

A) Single retry — one immediate retry attempt (same pattern as `EmailSender`'s single-reconnect-attempt in the Birthday Wish Email increment) before logging the failure and returning control to the caller

B) No retry — log the failure immediately on the first exception; simpler, and a missed audit row is already an accepted, logged gap under BR-24's fail-open design

X) Other (please describe after [Answer]: tag below)

[Answer]: A
