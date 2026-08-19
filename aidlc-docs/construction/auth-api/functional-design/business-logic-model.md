# Business Logic Model — auth-api

Technology-agnostic workflows for each of the 7 stories. Each workflow references the domain entities (`domain-entities.md`) and business rules (`business-rules.md`, `BR-#`) that govern it. Component/method names match `application-design/` for continuity into Code Generation.

## Workflow 1: Signup (US-1 / FR-1)
1. Rate-limit check (BR-16, per-IP only) — if exceeded, fail with a throttling response before touching business logic
2. Normalize submitted email (BR-1)
3. Check for an existing `User` with that email → if found, fail with `EmailAlreadyRegisteredError`
4. Validate password against BR-2 → if invalid, fail with a validation error
5. Hash password (BR-3)
6. Create `User` row
7. Return the public projection (`UserPublic`) — never the hash

**Inputs**: email, first_name, last_name, password
**Outputs**: `UserPublic` (success) | `EmailAlreadyRegisteredError` | validation error | throttling response
**Data touched**: `User` (insert)

## Workflow 2: Signin (US-2 / FR-2)
1. Rate-limit check (BR-14) — if exceeded, fail with a throttling response before touching business logic
2. Normalize submitted email (BR-1), look up `User`
3. If not found OR password verification fails (BR-3) → fail with generic `InvalidCredentialsError` (BR-4)
4. Issue access token + refresh token (BR-5, BR-6)
5. Persist `RefreshToken` row (tracks the new `jti`)
6. Return token pair

**Inputs**: email, password
**Outputs**: `{access_token, refresh_token}` (success) | `InvalidCredentialsError` | throttling response
**Data touched**: `User` (read), `RefreshToken` (insert)

## Workflow 3: Token Refresh (US-3 / FR-3)
1. Decode and validate the presented refresh token JWT (signature, expiry) → fail generically on any issue (BR-8)
2. Look up the corresponding `RefreshToken` row by `jti` → fail if missing or already revoked (BR-8)
3. Revoke the old `RefreshToken` row (BR-7)
4. Issue a new access token + new refresh token; persist new `RefreshToken` row (BR-7)
5. Return the new token pair

**Inputs**: refresh_token
**Outputs**: `{access_token, refresh_token}` (success) | authentication error
**Data touched**: `RefreshToken` (update old, insert new)

## Workflow 4: Forgot Password (US-4 / FR-4)
1. Rate-limit check (BR-14)
2. Normalize submitted email, look up `User`
3. If found: generate reset token (BR-10), persist `PasswordResetToken`, log raw token to console (dev-mode)
4. If not found: no data changes
5. Return the same generic acknowledgement in both branches (BR-9)

**Inputs**: email
**Outputs**: generic acknowledgement (always identical regardless of branch) | throttling response
**Data touched**: `PasswordResetToken` (insert, conditional)

## Workflow 5: Reset Password (US-5 / FR-5)
1. Hash the presented token, look up `PasswordResetToken` by hash → fail generically if not found/expired/used (BR-11)
2. Validate `new_password` (BR-2) → fail on invalid
3. Hash new password (BR-3), update `User.password_hash`
4. Mark `PasswordResetToken.used_at` (BR-11)
5. Revoke all `RefreshToken` rows for the user (BR-11)
6. Return generic acknowledgement

**Inputs**: reset_token, new_password
**Outputs**: generic acknowledgement (success) | generic error (invalid/expired/used token, or weak password)
**Data touched**: `User` (update), `PasswordResetToken` (update), `RefreshToken` (bulk update)

## Workflow 6: Get Current User (US-6 / FR-6)
1. Validate access token (signature, expiry) → fail with authentication error on any issue (BR-12)
2. Resolve `User` from the token's `sub` claim
3. Return public projection

**Inputs**: access_token (via Authorization header)
**Outputs**: `UserPublic` (success) | authentication error
**Data touched**: `User` (read)

## Workflow 7: Logout (US-7 / FR-7)
1. Validate access token (as in Workflow 6) → fail if invalid, no state change
2. Revoke the presented refresh token's `RefreshToken` row (BR-13) — other sessions unaffected
3. Return generic acknowledgement

**Inputs**: access_token (header), refresh_token (body)
**Outputs**: generic acknowledgement (success) | authentication error
**Data touched**: `RefreshToken` (update)

## Cross-Cutting Data Flow Summary
```
Signup ──────────────► User (insert)
Signin ──────────────► User (read) + RefreshToken (insert)
Refresh ─────────────► RefreshToken (update old, insert new)
Forgot Password ─────► PasswordResetToken (insert, conditional)
Reset Password ──────► User (update) + PasswordResetToken (update) + RefreshToken (bulk update)
Get Current User ────► User (read)
Logout ──────────────► RefreshToken (update)
```

## Error Taxonomy (technology-agnostic — maps to AuthExceptions in Application Design)
| Business Failure | Triggering Workflows |
|---|---|
| Email already registered | Signup |
| Password policy violation | Signup, Reset Password |
| Invalid credentials (generic) | Signin |
| Invalid/expired/malformed access token | Get Current User, Logout |
| Invalid/expired/revoked refresh token | Token Refresh |
| Invalid/expired/used reset token | Reset Password |
| Rate limit exceeded | Signin, Forgot Password, Signup |

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

## Workflow 8: Update Own Profile — extended (US-existing / FR-10)
`PATCH /users/me` gains `date_of_birth`:
1. (Existing steps unchanged: resolve authenticated user, normalize/validate `email` if provided)
2. If `date_of_birth` provided: validate against BR-17 (not future, ≤120 years ago) → fail with a validation error if out of bounds
3. Persist updated fields, including `date_of_birth`, via `UserRepository.update_profile`
4. Return updated `UserProfile` (now includes `date_of_birth`)

**Inputs**: (existing) first_name, last_name, email — plus `date_of_birth`
**Outputs**: `UserProfile` (success) | validation error
**Data touched**: `User` (update)

## Workflow 9: Daily Birthday Email Run (FR-11, FR-12, FR-13, FR-14)
Triggered by `BirthdayScheduler`'s cron trigger (00:00 Asia/Dhaka) — **no HTTP entrypoint** (FR-14).

1. Resolve `today` as a calendar date in the Asia/Dhaka timezone
2. Query `UserRepository.get_birthday_matches(today.month, today.day)`:
   - Matches BR-18 (month/day match, including the leap-day exception — a Feb-29 user matches only when `today` is itself Feb 29)
   - Excludes soft-deleted users (BR-19)
   - Excludes users already emailed this calendar year (BR-20)
3. For each matched user, in sequence:
   a. Build the fixed template (BR-22) with the user's `first_name`
   b. Call `EmailSender.send(user.email, subject, body)`
   c. On success: `UserRepository.mark_birthday_email_sent(user.id, today)` immediately (BR-20/BR-21)
   d. On failure: log failure (user id + reason), leave `last_birthday_email_sent_at` unchanged, continue to next user (BR-21)
4. Log one structured run summary: `{matched_count, sent_count, failed_count}` (BR-21)

**Inputs**: none (scheduler-triggered, no request payload)
**Outputs**: none returned to a caller — structured log summary only
**Data touched**: `User` (read for matching, update per successful send)

## Cross-Cutting Data Flow Summary (addition)
```
Update Own Profile (date_of_birth) ──► User (update)
Daily Birthday Email Run ────────────► User (read: matching) + User (update: idempotency, per successful send)
```

## Error Taxonomy (addition)
| Business Failure | Triggering Workflows |
|---|---|
| `date_of_birth` out of plausible bounds (BR-17) | Update Own Profile |
| Email delivery failure (per-user, non-aborting) | Daily Birthday Email Run |

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

## Workflow 2: Signin — extended (FR-15, FR-17)
Steps 1-3 unchanged (BR-14, BR-1, BR-4). Step 4 onward:
4. If step 3 failed (`InvalidCredentialsError`): before raising, call `AuditLogService.record(SIGNIN_FAILURE, email, user_id, ip_address)` — `user_id` is the resolved user's id if the email matched an account (wrong password) or `None` if it did not (BR-26); then raise the exception as before (BR-24: if this write itself fails, the exception is still raised — audit failure never blocks the auth outcome)
5. If step 3 succeeded: issue tokens (BR-5, BR-6), persist `RefreshToken` (unchanged), then call `AuditLogService.record(SIGNIN_SUCCESS, email, user.id, ip_address)`
6. Return token pair (success path) as before

**Inputs (addition)**: `ip_address` (router extracts via `get_remote_address`, same mechanism already used for rate limiting)
**Data touched (addition)**: `LoginAuditLog` (insert), structured log line (FR-17)

## Workflow 7: Logout — extended (FR-15, FR-17)
1. Validate access token (BR-12) — on failure: call `AuditLogService.record(LOGOUT_FAILURE, email_or_unknown, user_id_or_None, ip_address)` (`user_id` populated only if the token was resolvable enough to identify a user before failing — BR-26), then fail with the existing authentication error, no refresh-token state change
2. On success: revoke the presented refresh token's `RefreshToken` row (BR-13, unchanged), then call `AuditLogService.record(LOGOUT_SUCCESS, user.email, user.id, ip_address)`
3. Return generic acknowledgement (success path) as before

**Inputs (addition)**: `ip_address` (router extracts via `get_remote_address`)
**Data touched (addition)**: `LoginAuditLog` (insert), structured log line (FR-17)

## Workflow 10: Admin Login Audit Listing (FR-16)
1. Validate the caller is an authenticated admin (`get_current_admin_user`, existing dependency, unchanged pattern from `/admin/users`)
2. Query `AuditLogService.list_events(limit, offset)` → `LoginAuditLogRepository.list_recent` (ordered `occurred_at` descending, BR-27) + `LoginAuditLogRepository.count` for pagination metadata
3. Return the paginated list: event type, email, user_id (nullable), IP address, timestamp — no filtering support in this scope (BR-27)

**Inputs**: `limit`, `offset` (query params); admin bearer token (header)
**Outputs**: `LoginAuditLogListResponse` (success) | authorization error (non-admin/unauthenticated)
**Data touched**: `LoginAuditLog` (read)

## Cross-Cutting Data Flow Summary (addition)
```
Signin (both outcomes) ──────► User (read) [+ RefreshToken (insert) on success] + LoginAuditLog (insert)
Logout (both outcomes) ──────► RefreshToken (update, on success only) + LoginAuditLog (insert)
Admin Login Audit Listing ───► LoginAuditLog (read)
```

## Error Taxonomy (addition)
| Business Failure | Triggering Workflows |
|---|---|
| Non-admin/unauthenticated access | Admin Login Audit Listing |
| Audit write failure (never surfaced to caller, fail-open per BR-24) | Signin, Logout |

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

## Workflow 11: Create Task (FR-18, FR-19, FR-22)
1. Validate `assignee_id` references an existing, non-deleted user (BR-30) → fail with a validation error if not
2. Validate `end_date >= start_date` (BR-29) → fail with a validation error if not
3. Persist the new `Task` row
4. Return the full task representation

**Inputs**: name, description (optional), status, start_date, end_date, assignee_id
**Outputs**: `TaskView` (success) | validation error (bad assignee, bad date range, bad status, missing required field)
**Data touched**: `Task` (insert)

## Workflow 12: List Tasks (FR-20)
1. Query `Task` rows, paginated (`limit`/`offset`), no filters (BR-31)
2. Return the page plus total count

**Inputs**: limit, offset
**Outputs**: `TaskListResponse` (items, total, limit, offset)
**Data touched**: `Task` (read)

## Workflow 13: Get Task (FR-20)
1. Look up the `Task` by id → fail with not-found if missing
2. Return the full task representation — no authorization beyond authentication (BR-31)

**Inputs**: task_id
**Outputs**: `TaskView` (success) | not-found error
**Data touched**: `Task` (read)

## Workflow 14: Update Task (FR-18, FR-21, FR-22)
1. Look up the `Task` by id → fail with not-found if missing (checked before authorization, BR-32)
2. Check `current_user.id == task.assignee_id OR current_user.is_admin` → fail with an authorization error if neither holds, no change applied
3. If `assignee_id` is present in the request: validate it references an existing, non-deleted user (BR-30) → fail with a validation error if not
4. If `start_date` and/or `end_date` is present: validate the resulting pair has `end_date >= start_date` (BR-29, BR-33) → fail with a validation error if not
5. Apply only the fields present in the request (BR-33); persist
6. Return the updated task representation

**Inputs**: task_id, any subset of {name, description, status, start_date, end_date, assignee_id}
**Outputs**: `TaskView` (success) | not-found error | authorization error | validation error
**Data touched**: `Task` (update)

## Workflow 15: Delete Task (FR-21)
1. Look up the `Task` by id → fail with not-found if missing (checked before authorization, BR-32)
2. Check `current_user.id == task.assignee_id OR current_user.is_admin` → fail with an authorization error if neither holds, no change applied
3. Hard-delete the row (BR-34)
4. Return a generic deletion acknowledgement

**Inputs**: task_id
**Outputs**: generic acknowledgement (success) | not-found error | authorization error
**Data touched**: `Task` (delete)

## Cross-Cutting Data Flow Summary (addition)
```
Create Task ──────► User (read: assignee validation) + Task (insert)
List Tasks ────────► Task (read)
Get Task ──────────► Task (read)
Update Task ───────► Task (read, update) [+ User (read: assignee validation) if assignee_id changing]
Delete Task ───────► Task (read, delete)
```

## Error Taxonomy (addition)
| Business Failure | Triggering Workflows |
|---|---|
| Invalid/missing required field, bad status value | Create Task |
| `end_date` earlier than `start_date` | Create Task, Update Task |
| Unknown or deleted assignee | Create Task, Update Task |
| Task not found | Get Task, Update Task, Delete Task |
| Caller is neither the task's assignee nor an admin | Update Task, Delete Task |
