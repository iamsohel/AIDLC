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

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

### User (extended)

| Field | Type | Constraints |
|---|---|---|
| `date_of_birth` | Date (nullable) | Optional — settable via `PATCH /users/me` (FR-10). Must not be in the future, and no more than 120 years in the past (BR-17). `NULL` means the user never receives a birthday email. |
| `last_birthday_email_sent_at` | Date (nullable) | Set to the Asia/Dhaka send-date immediately after a successful birthday email send (FR-12). `NULL` or a prior calendar year means the user is eligible for this year's send. |

**Note**: `date_of_birth` and `last_birthday_email_sent_at` are plain business-date fields (no time component, no timezone) — the daily job resolves "today" once, in Asia/Dhaka, and compares against these dates as calendar dates.

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

### LoginAuditLog
Represents a single audit record of a signin or logout event (FR-15).

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | Primary key, generated on creation |
| `event_type` | Enum (`LoginAuditEventType`) | Required — one of `SIGNIN_SUCCESS`, `SIGNIN_FAILURE`, `LOGOUT_SUCCESS`, `LOGOUT_FAILURE` (BR-23) |
| `email` | String | Required — normalized lowercase (BR-25), as submitted, even when it does not match any account |
| `user_id` | UUID (nullable) | Foreign key → User — populated whenever the event resolves to a real account; null only for `SIGNIN_FAILURE` where the email matches no account (BR-26) |
| `ip_address` | String | Required — client IP as resolved by the existing `get_remote_address` mechanism |
| `occurred_at` | Timestamp | Set on creation, immutable |

**Relationship**: `User (0..1) ──── (0..N) LoginAuditLog` — a `LoginAuditLog` row may reference zero or one `User` (nullable FK); a `User` may have any number of associated audit rows. No cascade-delete behavior is designed (account deletion remains out of scope, per the base `User` entity's relationship notes).

**Retention**: Indefinite — no cleanup/archival logic exists in this scope (NFR-10).

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

### Task
Represents a unit of work assigned to a user (FR-18).

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | Primary key, generated on creation |
| `name` | String | Required, non-empty, max length 200 |
| `description` | String (nullable) | Optional, max length 2000 — the only optional field (FR-18) |
| `status` | Enum (`TaskStatus`) | Required — one of `TODO`, `IN_PROGRESS`, `DONE`, `CANCELLED` |
| `start_date` | Date | Required |
| `end_date` | Date | Required — must be on or after `start_date` (BR-29) |
| `assignee_id` | UUID | Required — foreign key → `User.id`, enforced at the database level (NFR-13); must reference an existing, non-deleted user at write time (BR-30) |
| `created_at` | Timestamp | Set on creation, immutable |
| `updated_at` | Timestamp | Updated whenever any field changes |

**No soft-delete field**: unlike `User`, `Task` has no `deleted_at` — deletion is a hard delete (FR-21, BR-34).

**Relationship**: `User (1) ──── (0..N) Task` (as assignee) — a `User` may be the assignee of any number of tasks; a `Task` has exactly one assignee at any point in time (reassignment via update replaces it, never adds a second). If the referenced user is later soft-deleted, the `Task` row itself is not modified — see BR-35.
