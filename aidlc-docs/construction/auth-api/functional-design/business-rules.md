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
