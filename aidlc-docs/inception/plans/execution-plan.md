# Execution Plan

## Detailed Analysis Summary

### Transformation Scope
- **Project Type**: Greenfield (no existing code)
- **Primary Changes**: Build a new, self-contained FastAPI authentication REST API (signup, signin, refresh, forgot-password, reset-password, get-current-user, logout) backed by PostgreSQL
- **Related Components**: None (single new service, no existing systems to integrate with)

### Change Impact Assessment
- **User-facing changes**: Yes — 7 new public API endpoints consumed by client applications on behalf of the Account Holder persona
- **Structural changes**: Yes — entire system is being created from scratch (data model, service layer, API layer)
- **Data model changes**: Yes — new `User`, `PasswordResetToken`, `RefreshToken` tables (FR-8)
- **API changes**: Yes — 7 new endpoints (FR-1 through FR-7)
- **NFR impact**: Yes — Security Baseline extension fully enforced (credentials, hashing, token handling, rate limiting); Property-Based Testing partially enforced (hashing/JWT invariants); Resiliency Baseline explicitly disabled (local-dev scope)

### Component Relationships
- **Primary Component**: Single new service — `auth-api` (FastAPI monolith)
- **Infrastructure Components**: None (local PostgreSQL instance only, no cloud IaC per NFR-4)
- **Shared Components**: None (greenfield, no existing shared libraries)
- **Dependent Components**: None (no other services call this yet)
- **Supporting Components**: None beyond the service itself (no monitoring/logging stack specified beyond structured logging per SECURITY-03)

### Risk Assessment
- **Risk Level**: Medium — credentials-handling system with security-sensitive flows (password hashing, JWT issuance/revocation, password reset token lifecycle), but contained blast radius (single local-dev service, no production deployment, no external integrations)
- **Rollback Complexity**: Easy — greenfield project, no production data or traffic to migrate
- **Testing Complexity**: Moderate — unit + integration + partial property-based tests required across 7 endpoints and 3 data models

## Workflow Visualization

```mermaid
flowchart TD
    Start(["User Request"])

    subgraph INCEPTION["🔵 INCEPTION PHASE"]
        WD["Workspace Detection<br/><b>COMPLETED</b>"]
        RA["Requirements Analysis<br/><b>COMPLETED</b>"]
        US["User Stories<br/><b>COMPLETED</b>"]
        WP["Workflow Planning<br/><b>COMPLETED</b>"]
        AD["Application Design<br/><b>EXECUTE</b>"]
        UG["Units Generation<br/>(Planning + Generation)<br/><b>EXECUTE</b>"]
    end

    subgraph CONSTRUCTION["🟢 CONSTRUCTION PHASE"]
        FD["Functional Design<br/><b>EXECUTE</b>"]
        NFRA["NFR Requirements<br/><b>EXECUTE</b>"]
        NFRD["NFR Design<br/><b>EXECUTE</b>"]
        ID["Infrastructure Design<br/><b>SKIP</b>"]
        CG["Code Generation<br/>(Planning + Generation)<br/><b>EXECUTE</b>"]
        BT["Build and Test<br/><b>EXECUTE</b>"]
    end

    subgraph OPERATIONS["🟡 OPERATIONS PHASE"]
        OPS["Operations<br/><b>PLACEHOLDER</b>"]
    end

    Start --> WD
    WD --> RA
    RA --> US
    US --> WP
    WP --> AD
    AD --> UG
    UG --> FD
    FD --> NFRA
    NFRA --> NFRD
    NFRD --> ID
    ID --> CG
    CG --> BT
    BT --> End(["Complete"])

    style WD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style AD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style UG fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style FD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style ID fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style CG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style BT fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000

    linkStyle default stroke:#333,stroke-width:2px
```

## Phases to Execute

### 🔵 INCEPTION PHASE
- [x] Workspace Detection (COMPLETED)
- [x] Reverse Engineering (SKIPPED — greenfield, no existing code)
- [x] Requirements Analysis (COMPLETED)
- [x] User Stories (COMPLETED — 7 stories, approved and pushed to Jira as SCRUM-8..14 under Epic auth-ixora/SCRUM-15)
- [x] Workflow Planning (IN PROGRESS — this document)
- [ ] Application Design — **EXECUTE**
  - **Rationale**: Multiple distinct service-layer components are needed (AuthService, TokenService, PasswordResetService, UserRepository, rate-limiting middleware) with business rules (password policy, token rotation/revocation, single-use reset tokens, generic-error/no-enumeration behavior) that need explicit definition before coding to avoid inconsistent implementation across the 7 endpoints.
- [ ] Units Generation — **EXECUTE**
  - **Rationale**: Required prerequisite output for Construction (per-unit loop) even though this is a single-service monolith. Will define the single `auth-api` unit, its internal module boundaries, and map all 7 stories to it, plus document greenfield code organization strategy.

### 🟢 CONSTRUCTION PHASE
- [ ] Functional Design — **EXECUTE**
  - **Rationale**: New data models (User, PasswordResetToken, RefreshToken) and non-trivial business logic (bcrypt hashing, JWT issuance/rotation, token revocation cascades, single-use reset token semantics) need detailed design before implementation.
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: Security Baseline is fully enforced and tech-stack choices remain open at the library level (JWT library, ORM, rate-limiting library, PBT framework wiring) — these need to be pinned down.
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: Follows directly from NFR Requirements executing; security and PBT patterns (e.g., how rate limiting is applied per-route, how Hypothesis strategies are structured) need to be incorporated into the design.
- [ ] Infrastructure Design — **SKIP**
  - **Rationale**: NFR-4 explicitly scopes this to local execution via `uvicorn` with env-var configuration; no containerization, no cloud resources, no deployment architecture in scope.
- [ ] Code Generation — **EXECUTE (ALWAYS)**
  - **Rationale**: Implementation planning and code generation needed for all 7 endpoints, data models, and supporting services.
- [ ] Build and Test — **EXECUTE (ALWAYS)**
  - **Rationale**: Unit, integration, and property-based test instructions needed per NFR-5.

### 🟡 OPERATIONS PHASE
- [ ] Operations — **PLACEHOLDER**
  - **Rationale**: Future deployment and monitoring workflows; out of scope for this local-dev project.

## Package Change Sequence
N/A — single greenfield package/service, no multi-module coordination required.

## Estimated Timeline
- **Total Phases**: 9 (2 remaining Inception + 5 Construction + Operations placeholder)
- **Estimated Duration**: Single focused session per stage; Construction is the largest effort given 7 endpoints + full security/PBT compliance

## Success Criteria
- **Primary Goal**: Working local FastAPI authentication service implementing all 7 endpoints per requirements.md, fully compliant with the enabled Security Baseline and partial PBT enforcement
- **Key Deliverables**: Application design (service/component definitions), unit-of-work docs, functional design, NFR requirements/design, generated code, build & test instructions
- **Quality Gates**: Security Baseline compliance summary (SECURITY-01..15, N/A items justified), PBT compliance summary (PBT-02,03,07,08,09), passing unit + integration tests
