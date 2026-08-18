# Execution Plan — Login Audit Logging (Feature Increment)

## Detailed Analysis Summary

### Transformation Scope (Brownfield)
- **Transformation Type**: Single component change — additive feature within the existing `auth-api` unit
- **Primary Changes**: New `LoginAuditLog` table + repository, `AuthService.signin`/`logout` extended to write audit records, new admin endpoint
- **Related Components**: `app/auth/service.py` (signin/logout), `app/auth/repository.py` or a new dedicated repository, `app/users/admin_router.py` (or a new audit-specific admin router)

### Change Impact Assessment
- **User-facing changes**: No — purely additive backend behavior + a new admin-only read endpoint
- **Structural changes**: Minor — new repository/model, no new package
- **Data model changes**: Yes — new `LoginAuditLog` table, Alembic migration
- **API changes**: Yes — one new endpoint, `GET /admin/audit/logins`
- **NFR impact**: Yes — new security-sensitive write path (must not reopen BR-4's enumeration protection), new query pattern to index for the admin endpoint

### Risk Assessment
- **Risk Level**: Medium — touches the signin/logout code path directly (security-sensitive), though the change itself (append an audit record) is low-complexity
- **Rollback Complexity**: Easy — additive table, no changes to existing response shapes/behavior
- **Testing Complexity**: Moderate — must verify the audit record's internal `user_id` differs from the HTTP response's enumeration-safe behavior without leaking anything to the caller

## Phases to Execute

### INCEPTION PHASE
- [x] Requirements Analysis (COMPLETED — approved 2026-08-17T03:22:00Z)
- [x] User Stories (SKIPPED — admin-facing single endpoint, no distinct personas)
- [x] Workflow Planning (this document)
- [ ] Application Design — **EXECUTE**
  - **Rationale**: New repository/service component and its interaction with the existing `AuthService`/admin router need clear boundaries before detailed design
- [ ] Units Generation — **SKIP**
  - **Rationale**: Stays within the existing single `auth-api` unit

### CONSTRUCTION PHASE (unit: auth-api)
- [ ] Functional Design — **EXECUTE**
  - **Rationale**: Business rules needed for exactly when/what gets recorded, and how the generic-failure-reason requirement (FR-15) is enforced without reopening BR-4
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: Indexing strategy for the new table (queried by the admin endpoint) needs a decision; no new external dependency expected
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: Logging pattern for the dual DB+log recording (FR-17), consistent with existing structured-logging conventions
- [ ] Infrastructure Design — **SKIP**
  - **Rationale**: Consistent with the project-wide decision (NFR-4) — local-dev only
- [ ] Code Generation — **EXECUTE (ALWAYS)**
- [ ] Build and Test — **EXECUTE (ALWAYS)**
  - **Rationale**: Scoped to this increment, same precedent as the Birthday Wish Email increment — the whole-unit Build and Test remains gated on the separately in-progress SCRUM-16..44 work

## Estimated Timeline
- **Total Stages (this increment)**: 5 remaining (Application Design, Functional Design, NFR Requirements, NFR Design, Code Generation) + increment-scoped Build and Test

## Success Criteria
- **Primary Goal**: Every signin success/failure and logout produces exactly one audit record, queryable by admins, without weakening BR-4's no-enumeration guarantee at the HTTP layer
- **Quality Gates**: No plaintext credentials/tokens in audit records or logs; admin endpoint deny-by-default; this increment's own PR passes the PR Readiness Gate (80% pass-rate, independent review, security review) before merge
