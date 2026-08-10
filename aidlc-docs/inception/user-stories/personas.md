# Personas — Authentication REST API

## Persona 1: Account Holder

**Role**: The single end-user role in this system. Anyone who registers, signs in, and manages access to their own account through this API.

**Characteristics**:
- Interacts with the API as a client of a consuming application (web/mobile frontend, or another backend service) — not directly via UI, since this project is API-only
- Has one email-based account; no administrative or elevated-privilege role exists in this system
- May be a first-time user (signing up) or a repeat user (signing in, recovering a forgotten password) — both contexts are covered by this single persona, per the approved single-persona approach

**Goals**:
- Create an account quickly with minimal friction (no email verification gate)
- Sign in reliably and stay signed in via token refresh without re-entering credentials constantly
- Recover access to their account if they forget their password, without needing support intervention
- Trust that their credentials and sessions are handled securely (password never exposed, sessions revocable)

**Pain Points This API Addresses**:
- Being locked out after forgetting a password with no self-service recovery path
- Sessions that don't expire or can't be revoked, creating lingering security risk
- Vague error messages that either leak information (e.g., confirming an email exists) or give no actionable feedback

## Persona-to-Story Mapping

| Persona | Stories |
|---|---|
| Account Holder | US-1 (Signup), US-2 (Signin), US-3 (Token Refresh), US-4 (Forgot Password), US-5 (Reset Password), US-6 (Get Current User), US-7 (Logout) |
