# Domain Entities — auth-api

Technology-agnostic entity definitions. ORM/SQLAlchemy specifics are deferred to Code Generation.

## User
Represents an Account Holder (the sole persona, per `personas.md`).

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | Primary key, generated on creation |
| `email` | String | Unique (case-insensitive — stored lowercase per Q4), required, valid email format |
| `first_name` | String | Required, non-empty |
| `last_name` | String | Required, non-empty |
| `password_hash` | String | Required, bcrypt hash — never exposed outside the entity boundary |
| `created_at` | Timestamp | Set on creation, immutable |
| `updated_at` | Timestamp | Updated whenever `password_hash` or profile fields change |

**Public projection** (`UserPublic`, returned by API): `id`, `email`, `first_name`, `last_name` — `password_hash`, `created_at`, `updated_at` are never serialized in API responses.

## PasswordResetToken
Represents a single-use password recovery credential (FR-4, FR-5).

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | Primary key |
| `user_id` | UUID | Foreign key → User, required |
| `token_hash` | String | Required — SHA-256 hash of the raw token; raw token is only ever logged to console (dev-mode), never persisted |
| `expires_at` | Timestamp | Required — set to `created_at + 24 hours` (FR-4) |
| `used_at` | Timestamp (nullable) | Null until consumed; set exactly once (single-use enforcement) |
| `created_at` | Timestamp | Set on creation |

**Validity rule**: A token is valid for use only if `used_at IS NULL AND expires_at > now()`.

## RefreshToken
Represents a revocation-trackable session credential (FR-3, FR-7).

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | Primary key |
| `user_id` | UUID | Foreign key → User, required |
| `token_identifier` | String | Required, unique — corresponds to the JWT `jti` claim; used to look up/revoke without needing the full token value |
| `expires_at` | Timestamp | Required — set to `created_at + 30 days` (Q1) |
| `revoked_at` | Timestamp (nullable) | Null until revoked (logout, rotation, or password reset cascade) |
| `created_at` | Timestamp | Set on creation |

**Validity rule**: A refresh token is valid for use only if `revoked_at IS NULL AND expires_at > now()`.

## Relationships
```
User (1) ──── (0..N) PasswordResetToken
User (1) ──── (0..N) RefreshToken
```
- A `User` may have multiple outstanding `RefreshToken` rows (one per active session/device)
- A `User` may accumulate multiple `PasswordResetToken` rows over time (old ones simply expire/become used; no cleanup logic required in this scope)
- Deleting a `User` is out of scope (no delete-account story exists) — no cascade-delete behavior needs to be designed
