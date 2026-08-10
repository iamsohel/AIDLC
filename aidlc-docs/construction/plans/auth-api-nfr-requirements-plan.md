# NFR Requirements Plan — auth-api

**Unit**: `auth-api`
**Focus**: Pin down remaining non-functional requirements and select the concrete tech stack (libraries) needed to implement Functional Design.

## Execution Checklist

- [x] Step 1: Analyze functional design artifacts (DONE as part of this plan's drafting)
- [x] Step 2: Ask clarifying questions on tech stack / remaining NFR gaps (this document)
- [x] Step 3: Collect and analyze answers for ambiguity
- [x] Step 4: Generate `nfr-requirements.md`
- [x] Step 5: Generate `tech-stack-decisions.md`
- [x] Step 6: Present completion message and request approval

## Already Decided (from requirements.md / functional design — NOT re-asked here)

- **Security**: Security Baseline fully enforced (SECURITY-01..15)
- **Availability/Scalability**: N/A — local-dev-only (NFR-4), single process, no deployment pipeline, no concurrent-scale requirement
- **Token strategy**: JWT, HS256, access=1hr/refresh=30days (BR-5, BR-6)
- **Rate limiting thresholds**: signin/forgot-password 10 req/min per-IP + 5 req/15min per-account; signup 5 req/hour per-IP (BR-14, BR-16)
- **PBT framework**: Hypothesis (NFR-PBT, PBT-09) — already committed in requirements.md
- **Database**: PostgreSQL (NFR-1)
- **Testing scope**: unit + integration tests (NFR-5) — pytest is the de facto standard for this and not treated as an open question; async support (`pytest-asyncio`) is required given the async architecture (Q5 from Application Design) and not separately questioned

## Clarifying Questions

### Question 1 — Python Version

Which Python version should the project target?

A) 3.11

B) 3.12

C) 3.13

D) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2 — Dependency Management

How should dependencies be managed?

A) `pip` + `requirements.txt` (simplest; satisfies SECURITY-10's "pinned dependency versions / lock file" requirement via pinned exact versions)

B) Poetry (`pyproject.toml` + lock file)

C) `uv` (`pyproject.toml` + lock file)

D) Other (please describe after [Answer]: tag below)

[Answer]: C

### Question 3 — JWT Library

Which library should implement JWT issuance/validation (`JWTUtils`)?

A) `PyJWT` — lightweight, minimal dependencies, straightforward HS256 support

B) `python-jose[cryptography]` — broader JOSE spec support, heavier dependency footprint

C) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 4 — ORM / DB Driver / Migrations

What should handle database access and schema migrations?

A) SQLAlchemy 2.0 (async engine) + `asyncpg` driver + Alembic for migrations

B) SQLModel (Pydantic-integrated, built on SQLAlchemy) + `asyncpg` + Alembic

C) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 5 — Password Hashing Library

Which library should implement bcrypt hashing (`PasswordUtils`)?

A) `bcrypt` (direct, minimal dependency)

B) `passlib[bcrypt]` (higher-level wrapper, supports future algorithm migration)

C) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 6 — Rate Limiting Library

Which library/approach should implement the `RateLimiter` component?

A) `slowapi` with its default in-memory storage backend — no extra infrastructure (Redis, etc.) needed for a single local-dev process

B) `fastapi-limiter` (Redis-backed) — requires a running Redis instance

C) Custom in-memory implementation (no third-party dependency)

D) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 7 — Structured Logging

SECURITY-03 requires structured logging with correlation/request IDs. What should implement this?

A) Python's built-in `logging` module configured with a JSON formatter and a request-ID-injecting filter/middleware

B) `structlog`

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 8 — Performance/Scalability Targets

Should this unit have formal performance targets (throughput, p95 latency, etc.), or is correctness with reasonable interactive latency sufficient given the local-dev/demo scope?

A) No formal targets — correctness and reasonable interactive latency (sub-second responses under normal local load) is sufficient

B) Define specific numeric targets (describe under Other)

C) Other (please describe after [Answer]: tag below)

[Answer]: A

**Instructions**: Please fill in the letter choice after each `[Answer]:` tag. Let me know when you're done.
