# Requirements Clarification Questions — Authentication REST API (FastAPI)

Please answer each question by filling in the letter choice after the `[Answer]:` tag. If none of the options match, choose "Other" and describe your preference. Let me know when you're done.

## Question 1 — User Identifier

What should users use to sign up and sign in?

A) Email address only

B) Username only

C) Both email and username (either can be used to sign in)

D) Other (please describe after [Answer]: tag below)

[Answer]: email , firstname, last name and password for signup and email and password for signin

## Question 2 — Email Verification on Signup

Should new accounts require email verification before they can sign in?

A) Yes — send a verification link/code and block sign-in until verified

B) No — account is active immediately after signup

C) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 3 — Password Policy

What password strength rules should be enforced at signup/reset?

A) Basic — minimum length only (e.g., 8+ characters)

B) Standard — minimum length + require upper/lower case, digit, and special character

C) No enforced policy (accept any non-empty password)

D) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4 — Password Hashing

Which password hashing algorithm should be used?

A) bcrypt

B) Argon2 (recommended, modern default)

C) No preference — you choose the best practice default

D) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 5 — Authentication Token Strategy

How should signed-in sessions be represented to API clients?

A) JWT access token only (stateless, no server-side session storage)

B) JWT access token + refresh token (supports token renewal without re-login)

C) Server-side session with opaque session token

D) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 6 — Forgot Password Delivery Mechanism

How should the password reset link/code be delivered to the user?

A) Real email delivery via SMTP (you'll provide SMTP credentials/config)

B) Real email delivery via a third-party transactional email API (e.g., SendGrid, SES)

C) Development/demo mode only — log the reset token/link to console instead of sending real email

D) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question 7 — Reset Token Expiry

How long should a password reset token remain valid?

A) 15 minutes

B) 1 hour

C) 24 hours

D) Other (please describe after [Answer]: tag below)

[Answer]: C

## Question 8 — Database

What database should store users and credentials?

A) PostgreSQL

B) MySQL

C) SQLite (simplest for local dev/demo)

D) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 9 — Rate Limiting / Brute-Force Protection

Should sign-in and forgot-password endpoints be protected against brute-force/abuse?

A) Yes — enforce rate limiting on auth endpoints (e.g., per-IP/per-account throttling)

B) No — not needed for this scope (e.g., internal tool, PoC)

C) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 10 — Deployment / Runtime Target

How will this API be run?

A) Local development only (uvicorn, no containerization needed)

B) Dockerized service (Dockerfile + docker-compose for local/dev)

C) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 11 — Testing Expectations

What level of automated testing do you expect?

A) Unit tests for core logic (auth service, password hashing, token generation)

B) Unit tests + integration tests (full request/response cycle against a test database)

C) Minimal/no automated tests needed

D) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 12 — Property-Based Testing Extension

Should property-based testing (PBT) rules be enforced for this project?

A) Yes — enforce all PBT rules as blocking constraints (recommended for projects with business logic, data transformations, serialization, or stateful components)

B) Partial — enforce PBT rules only for pure functions and serialization round-trips (suitable for projects with limited algorithmic complexity)

C) No — skip all PBT rules (suitable for simple CRUD applications, UI-only projects, or thin integration layers with no significant business logic)

D) Other (please describe after [Answer]: tag below)

[Answer]: B

## Question 13 — Security Baseline Extension

Should security extension rules be enforced for this project?

A) Yes — enforce all SECURITY rules as blocking constraints (recommended for production-grade applications — this involves authentication/credentials, so strongly recommended)

B) No — skip all SECURITY rules (suitable for PoCs, prototypes, and experimental projects)

C) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 14 — Resiliency Baseline Extension

Should the resiliency baseline be applied to this project?

A) Yes — apply the resiliency baseline as directional best practices and design-time guidance (recommended for business-critical workloads)

B) No — skip the resiliency baseline (suitable for PoCs, prototypes, and experimental projects where rapid iteration matters more than reliability)

C) Other (please describe after [Answer]: tag below)

[Answer]: A
