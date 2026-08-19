# Execution Plan — Tasks CRUD (Feature Increment)

## Detailed Analysis Summary

### Transformation Scope (Brownfield)
- **Transformation Type**: New domain entity within the existing `auth-api` unit — first non-auth, non-audit resource in this codebase
- **Primary Changes**: New `Task` table + repository + service + schemas + router, standard CRUD endpoint set under `/tasks`, FK to `User`
- **Related Components**: New `app/tasks/` package; reuses `app.auth.dependencies.get_current_user`/`get_current_admin_user` for authorization

### Change Impact Assessment
- **User-facing changes**: Yes — 5 new endpoints (`POST`/`GET`/`GET {id}`/`PATCH`/`DELETE /tasks`)
- **Structural changes**: Moderate — new top-level package, first cross-package FK dependency from a non-auth/non-audit domain into `User`
- **Data model changes**: Yes — new `Task` table, Alembic migration
- **API changes**: Yes — 5 new endpoints
- **NFR impact**: Yes — new non-owner authorization rule (assignee-or-admin for mutation) that's distinct from every existing pattern in this codebase (which has so far only been "any authenticated user" or "admin-only")

### Risk Assessment
- **Risk Level**: Low-Medium — no changes to existing auth/audit code paths, but the assignee-or-admin authorization check is new logic that needs careful testing
- **Rollback Complexity**: Easy — additive table and endpoints, no changes to existing response shapes/behavior
- **Testing Complexity**: Moderate — three-way authorization matrix (assignee / admin / neither) across update and delete, plus FK validation on create/update

## Phases to Execute

### INCEPTION PHASE
- [x] Requirements Analysis (COMPLETED — approved 2026-08-18T02:50:00Z)
- [x] User Stories (COMPLETED — US-8..US-12; awaiting approval alongside this plan)
- [x] Workflow Planning (this document)
- [ ] Application Design — **EXECUTE**
  - **Rationale**: New package boundary, component structure, and where the assignee-or-admin check lives (router dependency vs. service-layer check) need to be decided before detailed design
- [ ] Units Generation — **SKIP**
  - **Rationale**: Stays within the existing single `auth-api` unit — no indication this warrants a separate deployable unit

### CONSTRUCTION PHASE (unit: auth-api)
- [ ] Functional Design — **EXECUTE**
  - **Rationale**: Business rules needed for the assignee-or-admin mutation check, FK validation behavior, and date-range validation (FR-18, FR-21, FR-22)
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: Indexing strategy for `assignee_id` (a task list will commonly be viewed per-assignee even though FR-20 doesn't require filtering yet); no new external dependency expected
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: Concrete index/constraint decisions, and how the assignee-or-admin check is implemented as a reusable pattern (a first for this codebase — every prior authorization check has been "any authenticated user" or "admin-only", never "resource-owner-or-admin")
- [ ] Infrastructure Design — **SKIP**
  - **Rationale**: Consistent with the project-wide decision (NFR-4) — local-dev only
- [ ] Code Generation — **EXECUTE (ALWAYS)**
- [ ] Build and Test — **EXECUTE (ALWAYS)**
  - **Rationale**: Scoped to this increment, same precedent as Birthday Wish Email and Login Audit Logging — whole-unit Build and Test remains gated on the separately in-progress SCRUM-16..44 work

## Estimated Timeline
- **Total Stages (this increment)**: 5 remaining (Application Design, Functional Design, NFR Requirements, NFR Design, Code Generation) + increment-scoped Build and Test

## Success Criteria
- **Primary Goal**: Full CRUD on tasks (name, description, status, start/end date, assignee) with any authenticated user able to create/read, and only the assignee or an admin able to update/delete
- **Quality Gates**: `assignee_id` is a real, enforced FK to `User.id`; date-range validation holds on both create and update; this increment's own PR passes the PR Readiness Gate (80% pass-rate, independent review, security review) before merge
