# NFR Design Plan — auth-api

**Unit**: `auth-api`
**Focus**: Translate `nfr-requirements.md` into concrete design patterns and logical components.

## Execution Checklist

- [x] Step 1: Analyze NFR requirements (DONE as part of this plan's drafting)
- [x] Step 2: Ask clarifying questions on design patterns/logical components (this document)
- [x] Step 3: Collect and analyze answers for ambiguity
- [x] Step 4: Generate `nfr-design-patterns.md`
- [x] Step 5: Generate `logical-components.md`
- [x] Step 6: Present completion message and request approval

## Category Evaluation

- **Resilience Patterns**: Partially applicable — see Q1 (DB connection pool) and Q5 (secret rotation) below. Broader resiliency patterns (retries, circuit breakers, bulkheads) are **N/A**: the Resiliency Baseline extension was explicitly disabled in Requirements Analysis (local-dev-only, no deployment pipeline), and the only external dependency is a local PostgreSQL instance with no remote/flaky network calls to protect against.
- **Scalability Patterns**: **N/A** — `nfr-requirements.md` establishes no scaling requirement (single local process, NFR-4). No scaling mechanism, load boundary, or growth projection needs designing.
- **Performance Patterns**: Mostly **N/A** — no formal targets (Q8=A from NFR Requirements). The one relevant pattern (DB connection pooling) is covered by Q1.
- **Security Patterns**: Applicable — see Q3 (migration execution) and Q4 (request-ID/logging middleware) below. The bulk of security patterns (hashing, JWT, rate limiting, generic errors) are already fully specified by `business-rules.md` and `tech-stack-decisions.md`; not re-asked here.
- **Logical Components**: Applicable — see Q2 (health-check endpoint) below.

## Clarifying Questions

### Question 1 — Database Connection Pool

How should the async DB engine's connection pool be configured?

A) Use SQLAlchemy/SQLModel default async engine pool settings (no explicit tuning) — sufficient for local single-user dev use

B) Explicitly configure a small pool (e.g., `pool_size=5`, `pool_pre_ping=True` to proactively detect stale connections)

C) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2 — Health-Check Endpoint

Should a lightweight operational health-check endpoint be added (not one of the 7 auth stories, but a common local-dev/ops convenience)?

A) Yes — add `GET /health` returning basic liveness + DB-connectivity status

B) No — out of scope, stick strictly to the 7 endpoints in requirements.md

C) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 3 — Migration Execution Pattern

How should Alembic migrations be run?

A) Manually via CLI (`alembic upgrade head`) as a documented setup step — app does not touch migrations at runtime

B) Automatically applied by the app on startup

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4 — Request-ID / Correlation Logging

SECURITY-03 requires structured logging with correlation IDs. How should the request ID be generated/propagated?

A) FastAPI middleware generates a UUID per incoming request (reusing an incoming `X-Request-ID` header if present) and binds it into the logging context for that request's duration

B) No request-ID needed — out of scope

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 5 — JWT Signing Secret Strategy

Should the JWT signing secret support rotation?

A) Single static secret from an environment variable (`JWT_SECRET`), no rotation support — sufficient for local-dev scope

B) Support multiple active secrets (rotation) so tokens signed with a previous secret remain valid during a transition window

C) Other (please describe after [Answer]: tag below)

[Answer]: A

---

**Instructions**: Please fill in the letter choice after each `[Answer]:` tag. Let me know when you're done.
