# Unit of Work Story Map — auth-api

All 7 user stories map to the single `auth-api` unit (no decomposition needed — see `unit-of-work.md` for rationale).

| Story | Title | Functional Requirement(s) | Unit | Jira Issue |
|---|---|---|---|---|
| US-1 | Signup | FR-1, FR-8, FR-9 | auth-api | SCRUM-8 |
| US-2 | Signin | FR-2 | auth-api | SCRUM-9 |
| US-3 | Token Refresh | FR-3 | auth-api | SCRUM-10 |
| US-4 | Forgot Password | FR-4 | auth-api | SCRUM-11 |
| US-5 | Reset Password | FR-5, FR-9 | auth-api | SCRUM-12 |
| US-6 | Get Current User | FR-6 | auth-api | SCRUM-13 |
| US-7 | Logout | FR-7 | auth-api | SCRUM-14 |

**Epic**: All stories are grouped under Jira Epic `auth-ixora` (SCRUM-15), which corresponds 1:1 with the `auth-api` unit defined here.

## Coverage Check
- [x] All 7 stories (US-1 through US-7) assigned to a unit
- [x] No orphaned stories
- [x] No unit without stories
