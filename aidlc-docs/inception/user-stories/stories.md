# User Stories — Authentication REST API

**Persona**: Account Holder (see `personas.md`)
**Breakdown Approach**: Feature-Based (one story per endpoint/capability)
**Acceptance Criteria Format**: Given/When/Then, bundling happy path and edge cases within each story
**Traceability**: Each story references its source functional requirement(s) from `aidlc-docs/inception/requirements/requirements.md`

---

## US-1: Signup
**Traces to**: FR-1, FR-8 (data model), FR-9 (password policy)

**As an** Account Holder,
**I want** to create an account with my email, name, and a password,
**so that** I can start using the system under my own identity.

### Acceptance Criteria
- **Given** I provide a valid, unregistered email, first name, last name, and a password of at least 8 characters, **when** I submit signup, **then** my account is created immediately (no email verification required) and the response returns my public profile (id, email, first_name, last_name) without any password data.
- **Given** I provide an email that is already registered, **when** I submit signup, **then** I receive a clear error indicating the email is already in use.
- **Given** I provide a password shorter than 8 characters, **when** I submit signup, **then** I receive a validation error and no account is created.
- **Given** I provide a malformed email address, **when** I submit signup, **then** I receive a validation error and no account is created.
- **Given** my account is created, **when** I inspect the stored record, **then** my password is stored only as a bcrypt hash — never in plaintext, never returned in any API response, and never written to logs.

**INVEST check**: Independent (no dependency on other flows to test) · Negotiable (validation thresholds are configurable) · Valuable (enables all downstream usage) · Estimable · Small (single endpoint) · Testable (concrete Given/When/Then).

---

## US-2: Signin
**Traces to**: FR-2

**As an** Account Holder,
**I want** to sign in with my email and password,
**so that** I can access my account and authenticated features.

### Acceptance Criteria
- **Given** I provide my correct email and password, **when** I submit signin, **then** I receive a JWT access token and a JWT refresh token.
- **Given** I provide an incorrect password or an email that isn't registered, **when** I submit signin, **then** I receive the same generic "invalid credentials" error in both cases (so I cannot tell whether the email exists).
- **Given** I make repeated failed signin attempts in a short window, **when** I exceed the configured rate limit, **then** further attempts are throttled/rejected until the window resets.

**INVEST check**: Independent · Negotiable (token lifetimes configurable) · Valuable (core access flow) · Estimable · Small · Testable.

---

## US-3: Token Refresh
**Traces to**: FR-3

**As an** Account Holder,
**I want** to exchange my refresh token for a new access token,
**so that** I can stay signed in without re-entering my password every time my access token expires.

### Acceptance Criteria
- **Given** I present a valid, unexpired, non-revoked refresh token, **when** I call refresh, **then** I receive a new access token (and a rotated refresh token).
- **Given** I present an expired refresh token, **when** I call refresh, **then** I receive an authentication error and no new tokens are issued.
- **Given** I present a refresh token that has already been revoked (e.g., via logout or password reset), **when** I call refresh, **then** the request is rejected.

**INVEST check**: Independent · Negotiable · Valuable (session continuity) · Estimable · Small · Testable.

---

## US-4: Forgot Password
**Traces to**: FR-4

**As an** Account Holder,
**I want** to request a password reset when I've forgotten my password,
**so that** I can regain access without contacting support.

### Acceptance Criteria
- **Given** I submit an email address that is registered, **when** I request a password reset, **then** a single-use reset token is generated with a 24-hour expiry, and (in this project's dev-mode configuration) the token/link is logged to the application console rather than emailed.
- **Given** I submit an email address that is NOT registered, **when** I request a password reset, **then** I receive the exact same response as if it were registered (no indication either way), so the endpoint cannot be used to enumerate valid accounts.
- **Given** I make repeated forgot-password requests in a short window, **when** I exceed the configured rate limit, **then** further requests are throttled/rejected until the window resets.

**INVEST check**: Independent · Negotiable (delivery mechanism can later swap to real email) · Valuable (self-service recovery) · Estimable · Small · Testable.

---

## US-5: Reset Password
**Traces to**: FR-5, FR-9 (password policy)

**As an** Account Holder,
**I want** to set a new password using my reset token,
**so that** I can regain full access to my account after forgetting my password.

### Acceptance Criteria
- **Given** I present a valid, unexpired, unused reset token and a new password meeting the 8-character minimum, **when** I submit the reset, **then** my password is updated, the reset token is marked used (single-use), and all my existing refresh tokens are invalidated (forcing re-login on every other active session).
- **Given** I present an expired reset token, **when** I submit the reset, **then** I receive a generic error and my password is not changed.
- **Given** I present a reset token that has already been used once, **when** I submit the reset again with that token, **then** I receive a generic error and my password is not changed.
- **Given** I present a new password shorter than 8 characters, **when** I submit the reset, **then** I receive a validation error and my password is not changed.

**INVEST check**: Independent · Negotiable · Valuable (completes the recovery flow) · Estimable · Small · Testable.

---

## US-6: Get Current User
**Traces to**: FR-6

**As an** Account Holder,
**I want** to retrieve my own profile using my access token,
**so that** the client application I'm using can display who I am without asking me again.

### Acceptance Criteria
- **Given** I present a valid, unexpired access token, **when** I call get-current-user, **then** I receive my public profile (id, email, first_name, last_name).
- **Given** I present no token, an expired token, or a malformed/invalid-signature token, **when** I call get-current-user, **then** I receive an authentication error and no profile data.

**INVEST check**: Independent · Negotiable · Valuable · Estimable · Small · Testable.

---

## US-7: Logout
**Traces to**: FR-7

**As an** Account Holder,
**I want** to log out of my current session,
**so that** my refresh token can no longer be used to obtain new access tokens if it were compromised.

### Acceptance Criteria
- **Given** I present a valid access token and the refresh token tied to my current session, **when** I call logout, **then** that refresh token is revoked and any subsequent refresh attempt using it is rejected.
- **Given** I call logout without a valid access token, **when** the request is processed, **then** I receive an authentication error and no token state changes.

**INVEST check**: Independent · Negotiable · Valuable (session hygiene/security) · Estimable · Small · Testable.

---

## US-8: Create Task
**Traces to**: FR-18, FR-19, FR-22

**As an** Account Holder,
**I want** to create a task with a name, status, start date, end date, and an assignee,
**so that** I can track a piece of work and clearly assign accountability for it.

### Acceptance Criteria
- **Given** I provide a name, status (one of `TODO`/`IN_PROGRESS`/`DONE`/`CANCELLED`), `start_date`, `end_date` (on or after `start_date`), and an `assignee_id` referencing an existing, non-deleted user, **when** I submit task creation, **then** the task is created and I receive its full representation including a generated id.
- **Given** I omit the name, status, `start_date`, `end_date`, or `assignee_id`, **when** I submit task creation, **then** I receive a validation error and no task is created.
- **Given** I provide an `end_date` earlier than `start_date`, **when** I submit task creation, **then** I receive a validation error and no task is created.
- **Given** I provide an `assignee_id` that does not correspond to an existing, non-deleted user, **when** I submit task creation, **then** I receive a validation error and no task is created.
- **Given** I provide an unsupported status value, **when** I submit task creation, **then** I receive a validation error and no task is created.
- **Given** I omit `description`, **when** I submit task creation, **then** the task is created with a null description — the only optional field.

**INVEST check**: Independent · Negotiable (status set is fixed by this project, not user-configurable) · Valuable (core capability) · Estimable · Small (single endpoint) · Testable.

---

## US-9: List Tasks
**Traces to**: FR-20

**As an** Account Holder,
**I want** to list tasks with pagination,
**so that** I can see outstanding work without needing to already know individual task ids.

### Acceptance Criteria
- **Given** tasks exist, **when** I request the task list, **then** I receive a paginated response (items, total, limit, offset) containing tasks regardless of who created them or who they're assigned to.
- **Given** I supply `limit`/`offset` query parameters, **when** I request the task list, **then** exactly that page of results is returned, same convention as `GET /admin/users`.
- **Given** I am authenticated but hold no special role with respect to any task, **when** I request the task list, **then** I still receive the full list — reading tasks has no per-task restriction (FR-20).

**INVEST check**: Independent · Negotiable · Valuable · Estimable · Small · Testable.

---

## US-10: Get Task
**Traces to**: FR-20

**As an** Account Holder,
**I want** to retrieve a single task by id,
**so that** I can view its full details.

### Acceptance Criteria
- **Given** a task with the given id exists, **when** I request it, **then** I receive its full representation (name, description, status, start_date, end_date, assignee_id).
- **Given** no task with the given id exists, **when** I request it, **then** I receive a not-found error.

**INVEST check**: Independent · Negotiable · Valuable · Estimable · Small · Testable.

---

## US-11: Update Task
**Traces to**: FR-18, FR-21, FR-22

**As an** Account Holder who is either the task's current assignee or an administrator,
**I want** to update a task's fields,
**so that** I can correct or progress its details as work happens.

### Acceptance Criteria
- **Given** I am the task's current assignee, **when** I update any combination of name/description/status/start_date/end_date/assignee_id, **then** the change is applied and reflected in the response.
- **Given** I am an administrator but not the task's current assignee, **when** I update the task, **then** the change is applied identically to the assignee case.
- **Given** I am authenticated but am neither the task's current assignee nor an administrator, **when** I attempt to update the task, **then** I receive an authorization error and no field changes.
- **Given** my update would result in `end_date` earlier than `start_date` (using whichever of the two I'm not changing as-is), **when** I submit the update, **then** I receive a validation error and no change is applied.
- **Given** my update sets a new `assignee_id` that does not reference an existing, non-deleted user, **when** I submit the update, **then** I receive a validation error and no change is applied.

**INVEST check**: Independent · Negotiable · Valuable · Estimable · Small · Testable.

---

## US-12: Delete Task
**Traces to**: FR-21

**As an** Account Holder who is either the task's current assignee or an administrator,
**I want** to permanently delete a task,
**so that** I can remove work that is no longer relevant.

### Acceptance Criteria
- **Given** I am the task's current assignee, **when** I delete the task, **then** the row is permanently removed and a subsequent retrieval by id returns not-found.
- **Given** I am an administrator but not the task's current assignee, **when** I delete the task, **then** the deletion succeeds identically to the assignee case.
- **Given** I am authenticated but am neither the task's current assignee nor an administrator, **when** I attempt to delete the task, **then** I receive an authorization error and the task is not removed.

**INVEST check**: Independent · Negotiable · Valuable · Estimable · Small · Testable.

---

## Traceability Summary

| Story | Functional Requirement(s) | Persona |
|---|---|---|
| US-1 Signup | FR-1, FR-8, FR-9 | Account Holder |
| US-2 Signin | FR-2 | Account Holder |
| US-3 Token Refresh | FR-3 | Account Holder |
| US-4 Forgot Password | FR-4 | Account Holder |
| US-5 Reset Password | FR-5, FR-9 | Account Holder |
| US-6 Get Current User | FR-6 | Account Holder |
| US-7 Logout | FR-7 | Account Holder |
| US-8 Create Task | FR-18, FR-19, FR-22 | Account Holder |
| US-9 List Tasks | FR-20 | Account Holder |
| US-10 Get Task | FR-20 | Account Holder |
| US-11 Update Task | FR-18, FR-21, FR-22 | Account Holder |
| US-12 Delete Task | FR-21 | Account Holder |

No requirement among FR-1..FR-9 (original auth-api) or FR-18..FR-22 (Tasks CRUD) is without a corresponding story; no story exists without a traceable requirement. FR-10..FR-17 (Birthday Wish Email, Login Audit Logging) have no stories by design — those increments' User Stories stage was assessed and skipped (single-behavior/single-persona, no distinct user-facing workflow to narrate).
