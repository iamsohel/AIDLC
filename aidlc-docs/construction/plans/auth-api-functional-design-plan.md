# Functional Design Plan — auth-api

**Unit**: `auth-api` (single unit, see `unit-of-work.md`)
**Stories in scope**: US-1 through US-7 (all stories — see `unit-of-work-story-map.md`)
**Focus**: Technology-agnostic business logic — domain entities, business rules, validation, data flow. No infrastructure/library selection here (that's NFR Requirements/Design).

## Execution Checklist

- [x] Step 1: Analyze unit-of-work.md and unit-of-work-story-map.md (DONE as part of this plan's drafting)
- [x] Step 2: Ask clarifying questions on business logic gaps not already pinned down by requirements.md (this document)
- [x] Step 3: Collect and analyze answers for ambiguity
- [x] Step 4: Generate `business-logic-model.md`
- [x] Step 5: Generate `business-rules.md`
- [x] Step 6: Generate `domain-entities.md`
- [x] Step 7: Present completion message and request approval

## Already Decided (from requirements.md / stories.md / application-design — NOT re-asked here)

- 7 endpoints and their I/O contracts (FR-1..FR-7)
- Password: bcrypt hash, minimum 8 characters, no complexity rules (FR-9)
- Signin/forgot-password: generic responses, no user enumeration
- Reset token: single-use, 24-hour expiry, hashed at rest, logged to console in dev-mode (FR-4, FR-5)
- Reset password invalidates ALL existing refresh tokens for that user (FR-5)
- Data model field lists for User, PasswordResetToken, RefreshToken (FR-8)
- Refresh token rotation on every `/auth/refresh` call (services.md orchestration flow)
- Reset token format: cryptographically random opaque token (not a JWT), stored as a hash (e.g. SHA-256) — matches FR-8's "token (hashed at rest)" and is a standard, non-controversial pattern for single-use credentials; not treated as an open question

## Clarifying Questions

### Question 1 — Token Lifetimes

NFR-2 gives only illustrative examples ("e.g., 15 minutes" / "e.g., 7 days"). What exact lifetimes should be used?

A) Access token: 15 minutes, Refresh token: 7 days (as illustrated in NFR-2)

B) Access token: 30 minutes, Refresh token: 14 days

C) Access token: 1 hour, Refresh token: 30 days

D) Other (please describe after [Answer]: tag below)

[Answer]: C

### Question 2 — JWT Signing Algorithm

What signing algorithm should be used for access/refresh tokens?

A) HS256 (symmetric) — single shared secret key, simplest for a local single-process service

B) RS256 (asymmetric) — keypair, supports future multi-service token verification without sharing the signing secret

C) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3 — Rate Limiting Specifics

NFR-3 says "per-IP and/or per-account throttling" without specific numbers. What should the concrete rule be for `/auth/signin` and `/auth/forgot-password`?

A) Per-IP only: e.g. 5 requests/minute per IP, applied identically to both endpoints

B) Per-account only: e.g. 5 failed attempts/15 minutes per email/account, applied identically to both endpoints

C) Both per-IP AND per-account limits applied together (defense in depth) — e.g. 10 requests/minute per IP AND 5 requests/15 minutes per account

D) Other (please describe after [Answer]: tag below)

[Answer]: C

### Question 4 — Email Case Sensitivity

Should email matching (for uniqueness checks and lookups) be case-sensitive or case-insensitive?

A) Case-insensitive — normalize (lowercase) email on signup/lookup, so `User@example.com` and `user@example.com` are the same account (standard practice for email addresses)

B) Case-sensitive — stored and matched exactly as provided

C) Other (please describe after [Answer]: tag below)

[Answer]: A

---

**Instructions**: Please fill in the letter choice after each `[Answer]:` tag. Let me know when you're done.
