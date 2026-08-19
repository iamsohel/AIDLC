# Business Rules — auth-api

Consolidated, unambiguous business rules resolving all open questions from the Functional Design plan. Each rule traces to a functional requirement.

## BR-1: Email Normalization & Uniqueness (traces to FR-1, FR-8)
- Email is normalized to lowercase before any comparison, storage, or lookup (Q4=A)
- Uniqueness is enforced at the database level (unique constraint on the normalized `email` column) AND checked explicitly in `AuthService.signup` before insert (defense in depth, avoids relying solely on a DB error to detect duplicates)

## BR-2: Password Policy (traces to FR-9, SECURITY-12)
- Minimum 8 characters, no other complexity requirements
- Enforced at the API boundary via Pydantic schema validation AND re-validated in `AuthService` (signup and reset-password) so the rule cannot be bypassed by calling the service layer directly (e.g., from tests)

## BR-3: Password Storage (traces to FR-1, SECURITY-12)
- Passwords are hashed with bcrypt before storage; the plaintext password is never persisted, logged, or returned in any response
- Verification uses bcrypt's constant-time comparison (via the library's `checkpw`/`verify` function)

## BR-4: Signin Credential Verification (traces to FR-2)
- Given email + password, look up user by normalized email; if not found, OR if `verify_password` fails, return the identical `InvalidCredentialsError` in both cases — the caller cannot distinguish "email not found" from "wrong password"

## BR-5: Token Lifetimes (traces to NFR-2, Q1)
- Access token: 1 hour
- Refresh token: 30 days

## BR-6: JWT Signing (traces to NFR-2, Q2)
- HS256 (symmetric signing) using a server-side secret supplied via environment variable (never hardcoded, per SECURITY-12)
- Standard claims: `sub` (user id), `exp`, `iat`, `jti` (unique token identifier, used for refresh-token revocation tracking)

## BR-7: Refresh Token Rotation (traces to FR-3)
- On every successful `/auth/refresh` call: the presented refresh token is revoked (its `RefreshToken.revoked_at` set) and a brand-new refresh token (new `jti`, new DB row) is issued alongside a new access token
- A refresh token can only be used once — reuse of an already-rotated (now-revoked) token is rejected

## BR-8: Refresh Token Rejection Conditions (traces to FR-3)
A refresh token is rejected (generic authentication error, no new tokens issued) if ANY of:
- JWT signature is invalid or the token is malformed
- `exp` claim has passed
- No matching `RefreshToken` row exists for the `jti`, OR the matching row has `revoked_at IS NOT NULL`

## BR-9: Forgot Password — No Enumeration (traces to FR-4)
- Regardless of whether the submitted email matches a registered account, the endpoint returns the exact same generic acknowledgement response
- Internally: if the email matches, generate and persist a reset token (BR-10) and log it to console; if it does not match, do nothing further

## BR-10: Reset Token Generation (traces to FR-4, FR-8)
- A cryptographically random, URL-safe opaque token (not a JWT) is generated for the raw token value
- Only the SHA-256 hash of the raw token is persisted (`PasswordResetToken.token_hash`); the raw value is logged to console (dev-mode only, explicitly flagged) and never stored
- `expires_at` = creation time + 24 hours

## BR-11: Reset Password Validation & Effects (traces to FR-5)
A reset request is accepted only if the presented token, when hashed, matches a `PasswordResetToken` row where `used_at IS NULL AND expires_at > now()`. On any failure (not found, expired, already used), return a generic error with no detail on which condition failed.

On success:
1. Validate `new_password` against BR-2
2. Hash and persist the new password (BR-3) on the associated `User`
3. Mark the `PasswordResetToken` as used (`used_at = now()`) — single-use enforcement
4. Revoke ALL `RefreshToken` rows for that user (`revoked_at = now()` on every non-revoked row) — forces re-login on every session (FR-5)

## BR-12: Get Current User (traces to FR-6)
- Requires a valid, unexpired, correctly-signed access token
- On any validation failure (missing header, malformed token, expired, bad signature), return a generic authentication error — no profile data is included in the error response

## BR-13: Logout (traces to FR-7)
- Requires a valid access token (to identify the caller) AND the refresh token belonging to the session being ended
- Revokes only the presented refresh token (`revoked_at = now()`) — other active sessions/refresh tokens for the same user are unaffected
- Without a valid access token, the request is rejected before any token-state change occurs

## BR-14: Rate Limiting (traces to NFR-3, Q3)
Applied to `/auth/signin` and `/auth/forgot-password`, with BOTH limits active simultaneously (defense in depth):
- **Per-IP**: 10 requests / minute
- **Per-account** (keyed by the submitted email, normalized per BR-1): 5 requests / 15 minutes
- Exceeding either limit results in a throttling response for that request; the two limits are independent (either one tripping is sufficient to throttle)

## BR-15: Generic Error Responses (traces to SECURITY-09, SECURITY-15)
No business-rule failure response (invalid credentials, invalid/expired reset token, invalid refresh token, invalid access token) includes internal details, stack traces, or hints distinguishing the exact failure cause beyond what is explicitly specified above.

## BR-16: Signup Rate Limiting (traces to NFR-3 amendment 2026-08-09, user request)
- Applied to `/auth/signup`, per-IP only — 5 requests / hour per IP address
- No per-account key is used (there is no account yet at signup time, unlike BR-14's signin/forgot-password limits)
- Exceeding the limit results in a throttling response before any signup business logic (email-uniqueness check, hashing, insert) executes
- Rationale: mitigates automated/bulk fake-account creation (bot abuse) without requiring CAPTCHA or email verification, both out of scope per FR-1's "no email verification required" decision

---

## Feature Increment: Birthday Wish Email (added 2026-08-17)

## BR-17: `date_of_birth` Validation (traces to FR-10)
When set via `PATCH /users/me` (or the admin equivalent):
- Must not be a future date (relative to "today" in Asia/Dhaka)
- Must not be more than 120 years in the past
- Any other syntactically valid date is accepted — no additional business meaning is attached to the value beyond birthday matching (BR-18)
- Violating either bound is a validation error, same class as existing profile-update validation failures (generic 422-style response, no special handling)

## BR-18: Birthday Matching, Including Leap-Day (traces to FR-11)
- A user matches "today" if `date_of_birth.month == today.month AND date_of_birth.day == today.day`, where `today` is resolved once in the **Asia/Dhaka** timezone (NFR-7)
- **Leap-day exception**: a user born on **February 29** matches **only** when today is itself February 29 (i.e. only in actual leap years) — they are **not** shifted to February 28 or March 1 in non-leap years, and simply have no match that year
- Users with `date_of_birth IS NULL` never match

## BR-19: Exclusions (traces to FR-11, FR-5 Requirements Q5=A)
A user matching BR-18 is excluded from the send if either:
- `deleted_at IS NOT NULL` (soft-deleted), OR
- Idempotency exclusion applies (BR-20)

## BR-20: Idempotency Window (traces to FR-12)
- A user is skipped if `last_birthday_email_sent_at IS NOT NULL AND last_birthday_email_sent_at.year == today.year` — i.e. idempotency is **per calendar year**, not per exact day. Once emailed for a given year's birthday, no further birthday email is sent to that user until the following year, even if the job is re-triggered on a later date within the same year.
- On a successful send, `last_birthday_email_sent_at` is set to today's date (Asia/Dhaka) immediately for that user (per-user write, not batched — BR-21)
- On a failed send, `last_birthday_email_sent_at` is left unchanged, so the user remains eligible for a retry on a subsequent run (same day or later, as long as it's still the same matching year)

## BR-21: Run Failure Isolation & Observability (traces to NFR-8)
- A per-user send failure (`EmailSender.send` raising) is caught, logged (user id + failure reason, never the email body/subject content or full stack trace details beyond what's needed to diagnose), and the run continues to the next matched user — one user's failure never blocks or aborts the rest of the run
- No automatic retry-with-backoff is performed within a single run (Requirements NFR-8/Q7=A) — a failed user is only retried by a subsequent scheduled run (next day) or a manual re-trigger, either of which re-evaluates BR-20 fresh
- At the end of every run, `BirthdayEmailJob` logs one structured summary record: matched count, sent count, failed count — independent of whether the run had zero matches

## BR-22: Fixed Email Template (traces to FR-13)
- Subject: `"Happy Birthday, {first_name}!"`
- Body: a short, fixed plaintext greeting referencing `first_name` only — no other user data (email, account age, etc.) is included in the message content
- Not configurable in this scope (Requirements Q6=A)

---

## Feature Increment: Login Audit Logging (added 2026-08-17)

## BR-23: Event Capture Scope (traces to FR-15, Functional Design Q1=B)
- Every signin attempt produces exactly one audit record: `SIGNIN_SUCCESS` or `SIGNIN_FAILURE`
- Every logout attempt also produces exactly one audit record: `LOGOUT_SUCCESS` or `LOGOUT_FAILURE` (invalid/expired access token) — logout is captured symmetrically with signin rather than only on success, per Q1=B
- `LOGOUT_FAILURE` covers the same rejection conditions as Workflow 7's existing access-token validation (BR-12) — no new validation logic is introduced, only an audit write around the existing outcome

## BR-24: Audit Write Failure Handling — Fail Open (traces to Functional Design Q2=A)
- If persisting a `LoginAuditLog` row fails (e.g. a transient DB error), the underlying signin/logout request still completes/fails on its own merits — the audit failure never blocks, delays, or alters the primary auth outcome
- An audit write failure is logged separately (structured log line, distinct from the FR-17 dual-recording log line for a successful audit event) so the gap is observable without affecting the caller

## BR-25: Email Normalization on Audit Records (traces to Functional Design Q3=A)
- The `email` field on every `LoginAuditLog` row is normalized to lowercase (BR-1), consistent with how `User.email` itself is stored — this holds even when the email does not match any account (`SIGNIN_FAILURE` with an unknown email), so admin cross-referencing (FR-16) stays reliable

## BR-26: `user_id` Population — No-Enumeration Preserved (traces to FR-15, NFR-11)
- `user_id` is populated whenever the event resolves to a real account: `SIGNIN_SUCCESS` (always), `SIGNIN_FAILURE` where the submitted email matches an existing account but the password was wrong, `LOGOUT_SUCCESS`, and `LOGOUT_FAILURE` where the presented access token was valid enough to resolve a user before failing for another reason
- `user_id` is `NULL` only for `SIGNIN_FAILURE` where the submitted email matches no account, and for `LOGOUT_FAILURE` where no user could be resolved at all (e.g. malformed/unsigned token)
- This distinction is never surfaced in the HTTP response (BR-4 continues to govern the caller-visible outcome identically) — `user_id` is visible only to admins via FR-16, so populating it does not reopen the enumeration channel BR-4 closes

## BR-27: Admin Listing — Plain Pagination Only (traces to FR-16, Functional Design Q4=A)
- `GET /admin/audit/logins` supports `limit`/`offset` pagination only, same convention as `GET /admin/users` — no `user_id`/`event_type` filter parameters in this scope
- Results are ordered most-recent-first (`occurred_at` descending)

## BR-28: Dual Recording (traces to FR-17)
- Every audit event writes a `LoginAuditLog` DB row AND emits one structured log line (JSON, request-ID correlated, same logger/format as the rest of the app) in the same call — the DB row is the source of truth for FR-16; the log line is for real-time visibility
- Neither a plaintext password, token, nor reset-code value is ever included in the DB row or its corresponding log line (SECURITY-03, NFR-11)

---

## Feature Increment: Tasks CRUD (added 2026-08-18)

## BR-29: Task Field Validation (traces to FR-18, FR-22)
- `name` must be non-empty (after trimming) and no longer than 200 characters
- `status` must be one of `TODO`, `IN_PROGRESS`, `DONE`, `CANCELLED` — any other value is a validation error
- `start_date` and `end_date` are both required on creation; `end_date` must not be earlier than `start_date` — violating either bound is a validation error, no task is created

## BR-30: Assignee Validation (traces to FR-18)
- `assignee_id` must reference an existing `User` row with `deleted_at IS NULL` at the moment of the write
- Checked on every `create`, and on every `update` that changes `assignee_id` — an update that does not touch `assignee_id` does not re-validate the existing (possibly since-deleted) assignee (see BR-35)
- Violating this is a validation error; no task is created/updated

## BR-31: Unrestricted Read Access (traces to FR-20)
- Any authenticated user may list all tasks or retrieve any single task by id — there is no per-task ownership or assignee restriction on reads
- A request for a non-existent task id returns a not-found error regardless of caller identity

## BR-32: Mutation Authorization — Assignee or Admin (traces to FR-21)
- `PATCH`/`DELETE` on a task is permitted only if `current_user.id == task.assignee_id` OR `current_user.is_admin`; any other authenticated caller receives an authorization error and no change is applied
- The not-found check runs first: a request for a non-existent task id returns not-found regardless of caller identity, never an authorization error — consistent with BR-31, since task existence is already public information via unrestricted read (no enumeration concern to protect)

## BR-33: Partial Update Semantics (traces to FR-21)
- `PATCH` updates only the fields present in the request body; omitted fields are left unchanged (same convention as the existing `UserUpdateRequest` pattern)
- BR-29's date-range check re-runs only when `start_date` and/or `end_date` is present in the request, evaluated against the resulting (possibly mixed old/new) pair
- BR-30's assignee validation re-runs only when `assignee_id` is present in the request

## BR-34: Hard Delete (traces to FR-21)
- `DELETE /tasks/{task_id}` permanently removes the row — there is no `deleted_at`/soft-delete field on `Task` (unlike `User`), and no recovery path once deleted

## BR-35: Deleted-Assignee Tasks Are Not Auto-Modified (traces to FR-18, consequence of existing user-deactivation behavior)
- If a task's assignee is later soft-deleted (via the existing self-service or admin deactivation flow), the task row itself is not automatically reassigned, flagged, or altered — it continues to list/read normally (BR-31) with its now-stale `assignee_id`
- The deleted user can no longer authenticate at all (existing `deleted_at` check in `get_current_user`), so they cannot exercise assignee mutation rights (BR-32) going forward — only an admin can update/delete such a task, including reassigning it to a new (non-deleted) assignee
