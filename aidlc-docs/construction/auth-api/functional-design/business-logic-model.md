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
