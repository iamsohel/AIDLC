# Unit of Work Dependency Matrix — auth-api

## Inter-Unit Dependencies
| Unit | Depends On | Depended On By |
|---|---|---|
| `auth-api` | None (no other units exist in this system) | None (no other units/consumers exist yet) |

**N/A rationale**: This system has exactly one unit. There is no inter-unit dependency graph to manage — see `component-dependency.md` (Application Design) for the intra-unit component dependency matrix, which covers all real coupling in this system (`AuthRouter` → `AuthService` → repositories/utilities, etc.).

## External System Dependencies (outside the unit boundary, but still relevant)
| External Dependency | Nature | Notes |
|---|---|---|
| PostgreSQL | Data store | Local instance, TLS-encrypted connection (NFR-1) |
| None (email provider) | N/A | Forgot-password logs the reset link to console instead of sending real email, per FR-4 dev-mode decision — no external email service dependency |

## Future Extraction Considerations
None identified. If this system grows to include additional bounded contexts (e.g., a separate user-profile-management service, billing, notifications), those would become new units at that time, each with their own dependency entries. No such need exists in current scope.
