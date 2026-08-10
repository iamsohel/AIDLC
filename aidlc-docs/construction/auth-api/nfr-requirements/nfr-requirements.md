# NFR Requirements — auth-api

## Security
Full Security Baseline enforcement (SECURITY-01..15) as established in `requirements.md`. Highlights relevant to this unit's implementation (see `tech-stack-decisions.md` for the libraries realizing these):
- TLS-encrypted PostgreSQL connection (SECURITY-01)
- Structured JSON logging with request-correlation IDs; no passwords/tokens/reset codes in logs, except the explicitly flagged dev-mode reset-token console log (SECURITY-03)
- Pydantic-schema input validation on every endpoint; ORM-only queries, no raw SQL (SECURITY-05)
- Deny-by-default access control on `/auth/me`, `/auth/logout`, `/auth/refresh` (SECURITY-08)
- Generic error responses in production; no default credentials (SECURITY-09)
- Pinned dependency versions via `uv.lock` (SECURITY-10)
- Auth logic isolated in the `auth` package; rate limiting per BR-14/BR-16 (SECURITY-11)
- bcrypt via `passlib`, min 8-char password policy, no hardcoded secrets — JWT signing key via environment variable (SECURITY-12)
- Audit-relevant logging of auth events without leaking sensitive values (SECURITY-13/14)
- All DB calls wrapped with explicit error handling; fail closed; global exception handler (SECURITY-15)

## Performance
- No formal throughput/latency targets (local-dev/demo scope, Q8=A)
- Expectation: correctness first; interactive (sub-second) response times under normal local single-user load are sufficient
- Async I/O end-to-end (per Application Design Q5) is used for architectural correctness (non-blocking event loop), not to hit a specific numeric target

## Scalability
N/A — single local process via `uvicorn`, no horizontal scaling, no load balancing, no auto-scaling (NFR-4). Not revisited unless the project's deployment scope changes.

## Availability
N/A — local-dev-only, no uptime SLA, no failover/disaster-recovery requirement (NFR-4, Resiliency Baseline explicitly disabled).

## Reliability
- Fail-closed error handling: any unexpected exception (e.g., DB connection failure) results in a generic 500 response via `GlobalExceptionHandlers`, never a partial/inconsistent state exposed to the client (SECURITY-15)
- Refresh token rotation (BR-7) and reset-token single-use (BR-11) enforcement rely on DB transactional consistency — service methods that mutate multiple rows (e.g., reset-password: update password + mark token used + revoke all refresh tokens) execute within a single DB transaction so partial failure cannot leave inconsistent state

## Maintainability
- Type-annotated Python throughout (SQLModel + Pydantic provide this natively)
- `uv` lock file ensures reproducible installs
- Feature-grouped code organization (per Application Design) keeps all auth logic co-located for a project this size
- Test coverage per NFR-5: unit tests (business rules, utilities), integration tests (full request/response cycles per endpoint), property-based tests via Hypothesis for the PBT-partial-enforced rules (PBT-02, 03, 07, 08, 09 — round-trip/invariant testing of hashing and JWT encode/decode)

## Usability
N/A — this is a backend REST API with no UI; usability is expressed only as clear, consistent JSON error/response shapes (covered under Security's generic-error-response rule and the API contracts in `component-methods.md`)

## Property-Based Testing (Partial Enforcement — carried from requirements.md)
- Framework: Hypothesis (already committed, PBT-09)
- PBT-02 (round-trip): JWT encode → decode returns original claims (via `python-jose`)
- PBT-03 (invariant): password hashing never returns plaintext; `passlib` verify is consistent for any generated valid password
- PBT-07 (generator quality): Hypothesis strategies built for emails, passwords, and token payloads — not raw primitives
- PBT-08 (shrinking/reproducibility): Hypothesis's built-in shrinking enabled by default; failure seeds logged
