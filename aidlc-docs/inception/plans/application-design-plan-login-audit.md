# Application Design Plan — Login Audit Logging (Feature Increment)

## Plan Steps

- [ ] Generate `components.md` additions — new component(s) with high-level responsibilities
- [ ] Generate `component-methods.md` additions — method signatures for new components
- [ ] Generate `services.md` additions — orchestration pattern
- [ ] Generate `component-dependency.md` additions — dependency/communication relationships
- [ ] Update consolidated `application-design.md`
- [ ] Validate against `requirements.md` FR-15..FR-17 / NFR-10..NFR-11

## Context Notes

- This project's existing precedent (from both the original auth-api design and the Birthday Wish Email increment) is a single-package (`app/auth/`), single-orchestrator-per-concern style — `AuthService` owns all signin/logout/etc. business logic directly, rather than delegating to specialized sub-services.
- `AuthService.signin` and `AuthService.logout` are the two existing methods that would need to trigger an audit-record write.
- The new admin endpoint has no natural existing home: `app/users/admin_router.py` handles user CRUD, not audit data.

## Questions

### Question 1

Where should the new `LoginAuditLog` model/repository live?

A) Inside `app/auth/` (alongside `models.py`/`repository.py`) — matches this project's existing single-package convention

B) A new `app/audit/` package — separates audit-log concerns from core auth entities as the codebase grows

X) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2

How should the write path (recording an event on signin/logout) and read path (serving the admin endpoint) be structured?

A) A single new `AuditLogService` owns both: `AuthService.signin`/`logout` call into it to write records, and the new admin route calls it to read them — separates "what happened" from "authenticate/authorize" while still being one cohesive component

B) No new service: `AuthService` writes audit records directly via a new `LoginAuditLogRepository` (matching the existing "AuthService owns everything" precedent), and the read path is added to the existing `UserService` even though it's not strictly about `User` CRUD

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

Where should `GET /admin/audit/logins` live?

A) A new route added to the existing `app/users/admin_router.py`

B) A new dedicated router file (e.g. `app/auth/audit_router.py`, or `app/audit/router.py` if Q1=B)

X) Other (please describe after [Answer]: tag below)

[Answer]: B
