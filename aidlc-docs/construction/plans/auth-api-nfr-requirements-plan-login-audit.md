# NFR Requirements Plan — Login Audit Logging (unit: auth-api)

## Plan Steps

- [x] Generate `nfr-requirements.md` additions — reliability (transactional isolation for fail-open writes), security (IP source trust), maintainability (indexing)
- [x] Generate `tech-stack-decisions.md` additions — no new libraries expected (reuses existing SQLAlchemy session + structured logging), documented explicitly as a decision
- [x] Validate against `application-design/` (AuditLogService, LoginAuditLogRepository) and `functional-design/` (BR-23..BR-28) for this increment

## Context Notes

- No new third-party dependency is anticipated — `AuditLogService` reuses the existing async SQLAlchemy session pattern and the existing JSON structured-logging module (`app/logging_config.py`), unlike Birthday Wish Email which needed new SMTP/scheduler libraries.
- Performance/Scalability/Availability remain N/A project-wide (local-dev/demo scope, inherited from the base `nfr-requirements.md`) — not reopened here.

## Questions

### Question 1

BR-24 requires audit writes to "fail open" — a `LoginAuditLog` write failure must never block or roll back the signin/logout it's recording. If the audit write shares the _same_ DB transaction/session as the signin/logout's own state changes (e.g. the `RefreshToken` insert), a failure there would roll back that transaction too, which would violate BR-24. How should this be handled?

A) Audit write uses its own independent DB session/transaction, committed separately from the primary auth action's session — a failure there cannot roll back anything else, directly guaranteeing BR-24

B) Audit write happens in the same session as the primary action, but wrapped in its own try/except that swallows any exception before it can propagate and trigger a rollback of the outer transaction — one session, but isolated failure handling

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2

`ip_address` on a `LoginAuditLog` row (and the existing rate-limiter) is resolved via `get_remote_address`. In this project's deployment scope (local-dev/demo, no reverse proxy/load balancer — NFR-4), should the audit log trust proxy headers (`X-Forwarded-For`) for the IP value, or only the direct TCP connection address?

A) Direct connection address only (`request.client.host`) — simplest, matches the "no deployment topology" scope (NFR-4); if a proxy is ever added later, this can be revisited then

B) Trust `X-Forwarded-For` if present, falling back to the direct connection address — more "production-realistic," but a spoofable header with no proxy in front of it in this project's actual scope today

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

`LoginAuditLog` has indefinite retention (NFR-10) — the table grows unbounded over the life of the deployment. Given the admin endpoint (FR-16) queries it ordered by `occurred_at` descending with pagination, should the table have a DB index beyond the primary key?

A) Add an index on `occurred_at` (descending) — directly supports the admin listing's ordering/pagination query pattern, the only query this table currently serves

B) No additional index — local-dev/demo scale (NFR-4) means table size will never be large enough to matter; add later if it becomes a real concern

X) Other (please describe after [Answer]: tag below)

[Answer]: B
