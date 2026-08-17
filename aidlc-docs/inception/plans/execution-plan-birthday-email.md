# Execution Plan — Birthday Wish Email (Feature Increment)

## Detailed Analysis Summary

### Transformation Scope (Brownfield)
- **Transformation Type**: Single component change — additive feature within the existing `auth-api` unit, no architectural transformation
- **Primary Changes**: New `date_of_birth` + idempotency field on `User`; new email-delivery integration (SMTP); new in-process scheduled job (APScheduler)
- **Related Components**: `app/auth/models.py` (User), `app/auth/repository.py` (query support), a new email-sending module, a new scheduler/job module, app startup wiring (`app/main.py`)

### Change Impact Assessment
- **User-facing changes**: Yes (indirect) — users receive an email on their birthday; no UI/API surface change
- **Structural changes**: Yes — new scheduler lifecycle hook added to the FastAPI app startup/shutdown
- **Data model changes**: Yes — two new nullable columns on `User` (`date_of_birth`, `last_birthday_email_sent_at`), requires an Alembic migration
- **API changes**: No — no new/changed endpoints (FR-14)
- **NFR impact**: Yes — new external dependency (SMTP), new timezone-aware scheduling requirement, new failure/observability handling for a background job

### Component Relationships (Brownfield)
- **Primary Component**: `auth-api` unit (existing) — this increment extends it rather than creating a new unit
- **Infrastructure Components**: None (local-dev only, per NFR-4 — Infrastructure Design skipped project-wide)
- **Shared Components**: `User` model/repository (extended, not replaced)
- **Dependent Components**: None — no other unit depends on this feature
- **Supporting Components**: App lifespan/startup wiring in `app/main.py`; structured logging conventions already established

### Risk Assessment
- **Risk Level**: Medium — touches a shared table (`User`) and introduces two new external-facing concerns (SMTP client, scheduler) that don't exist yet in the codebase
- **Rollback Complexity**: Easy — new columns are nullable/additive, the job can be disabled by not starting the scheduler, no existing endpoint behavior changes
- **Testing Complexity**: Moderate — requires mocking SMTP and simulating date/timezone boundaries for the matching + idempotency logic

## Workflow Visualization

```mermaid
flowchart TD
    Start(["Birthday Wish Email Request"])

    subgraph INCEPTION["INCEPTION PHASE"]
        RA["Requirements Analysis<br/><b>COMPLETED</b>"]
        US["User Stories<br/><b>SKIP</b>"]
        WP["Workflow Planning<br/><b>COMPLETED</b>"]
        AD["Application Design<br/><b>EXECUTE</b>"]
        UG["Units Generation<br/><b>SKIP</b>"]
    end

    subgraph CONSTRUCTION["CONSTRUCTION PHASE"]
        FD["Functional Design<br/><b>EXECUTE</b>"]
        NFRA["NFR Requirements<br/><b>EXECUTE</b>"]
        NFRD["NFR Design<br/><b>EXECUTE</b>"]
        ID["Infrastructure Design<br/><b>SKIP</b>"]
        CG["Code Generation<br/><b>EXECUTE</b>"]
        BT["Build and Test<br/><b>EXECUTE</b>"]
    end

    Start --> RA --> WP --> AD --> FD --> NFRA --> NFRD --> CG --> BT --> End(["Complete"])
    WP -.-> US
    WP -.-> UG

    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style AD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style FD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style CG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style BT fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style UG fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style ID fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000

    linkStyle default stroke:#333,stroke-width:2px
```

## Phases to Execute

### INCEPTION PHASE
- [x] Requirements Analysis (COMPLETED — approved 2026-08-17T00:15:00Z)
- [x] User Stories (SKIPPED — internal scheduled job, no UI, no distinct personas, no objection at approval)
- [x] Workflow Planning (this document)
- [ ] Application Design — **EXECUTE**
  - **Rationale**: Two new components (email-sending module, scheduler/job module) plus their interaction with the existing `User` repository need clear boundaries and interfaces before Functional/Code design
- [ ] Units Generation — **SKIP**
  - **Rationale**: Stays entirely within the existing single `auth-api` unit — no new endpoints, no multi-package decomposition needed

### CONSTRUCTION PHASE (unit: auth-api)
- [ ] Functional Design — **EXECUTE**
  - **Rationale**: New business rules to formalize — birthday month/day matching, soft-delete exclusion, idempotency ("already sent today") logic, and the extended `User` domain entity
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: Tech stack selection needed — SMTP client library (e.g. `aiosmtplib`) and scheduler library (e.g. `APScheduler`) are not yet chosen anywhere in the project
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: Failure-handling/observability pattern for the job run (per-run summary logging, non-aborting per-user failures) and scheduler startup/shutdown lifecycle need to be designed before code generation
- [ ] Infrastructure Design — **SKIP**
  - **Rationale**: Consistent with the project-wide decision (NFR-4) — local-dev only, no cloud/deployment architecture in scope
- [ ] Code Generation — **EXECUTE (ALWAYS)**
  - **Rationale**: Implementation planning and code generation needed
- [ ] Build and Test — **EXECUTE (ALWAYS)**
  - **Rationale**: This increment's tests will be added to the same `auth-api` unit's build-and-test pass; the project-wide Build and Test stage (already pending for the in-progress SCRUM-16..44 work) will cover both once all code generation for the unit is complete

## Package Change Sequence
Single unit (`auth-api`) — no cross-package sequencing required. This increment's Construction stages run independently of (and can interleave with) the already-in-progress SCRUM-16..44 code generation, since it touches different files (new email/scheduler modules, additive `User` columns) with no functional overlap.

## Estimated Timeline
- **Total Stages (this increment)**: 5 remaining (Application Design, Functional Design, NFR Requirements, NFR Design, Code Generation) + shared Build and Test
- **Estimated Duration**: Small-to-moderate — single unit, additive changes, no new external services beyond SMTP config

## Success Criteria
- **Primary Goal**: Users with a matching `date_of_birth` receive exactly one birthday email per year, sent automatically at 00:00 Asia/Dhaka time, with no manual trigger required
- **Key Deliverables**: `date_of_birth` + idempotency migration, SMTP email-sending module, APScheduler-based daily job wired into app startup/shutdown, unit/integration tests with mocked SMTP
- **Quality Gates**: No duplicate sends on same-day re-run; soft-deleted users excluded; job failures for one user don't block others; SMTP credentials never hardcoded (SECURITY-01/12)
