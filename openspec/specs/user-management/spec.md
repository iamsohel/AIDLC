# user-management Specification

## Purpose

Lets an authenticated user manage their own account, and lets an admin manage any user account, covering read, update, and deactivation with the authorization rules that govern who may act on which account.

## Requirements

### Requirement: Self-service profile read
An authenticated user SHALL be able to retrieve their own account details.

#### Scenario: User reads own profile
- **WHEN** an authenticated, non-deleted user sends `GET /users/me`
- **THEN** the system returns their `id`, `email`, `first_name`, `last_name`, `created_at`, and `updated_at`, and does not return `password_hash`

#### Scenario: Unauthenticated request rejected
- **WHEN** a request to `GET /users/me` carries no valid access token
- **THEN** the system responds with 401 and no user data is returned

### Requirement: Self-service profile update
An authenticated user SHALL be able to update their own `first_name`, `last_name`, and `email`, and no other user's.

#### Scenario: User updates own name
- **WHEN** an authenticated user sends `PATCH /users/me` with a new `first_name` and/or `last_name`
- **THEN** the system persists the change and returns the updated profile

#### Scenario: User changes own email to an available address
- **WHEN** an authenticated user sends `PATCH /users/me` with an `email` not used by any other account
- **THEN** the system persists the new email and returns the updated profile

#### Scenario: User changes own email to one already in use
- **WHEN** an authenticated user sends `PATCH /users/me` with an `email` already registered to a different account
- **THEN** the system rejects the request with 409 and makes no change

### Requirement: Self-service account deactivation
An authenticated user SHALL be able to deactivate (soft-delete) their own account.

#### Scenario: User deactivates own account
- **WHEN** an authenticated, non-deleted user sends `DELETE /users/me`
- **THEN** the system sets `deleted_at` on their account, the response confirms deactivation, and all of that user's outstanding refresh tokens stop working

#### Scenario: Already-deactivated user repeats the request
- **WHEN** a user whose account already has `deleted_at` set sends `DELETE /users/me` (using a token issued before deactivation)
- **THEN** the system responds with 401, consistent with deactivated accounts being unauthenticatable — the request never reaches a state where "deactivate again" is a meaningful distinct outcome

### Requirement: Admin user listing
An admin SHALL be able to list user accounts.

#### Scenario: Admin lists users
- **WHEN** an authenticated admin sends `GET /admin/users`
- **THEN** the system returns a paginated list of active (non-deleted) user accounts, excluding `password_hash`

#### Scenario: Non-admin attempts to list users
- **WHEN** an authenticated, non-admin user sends `GET /admin/users`
- **THEN** the system responds with 403 and no user list is returned

### Requirement: Admin user read
An admin SHALL be able to retrieve any single user account by id.

#### Scenario: Admin reads another user's profile
- **WHEN** an authenticated admin sends `GET /admin/users/{id}` for an existing user
- **THEN** the system returns that user's `id`, `email`, `first_name`, `last_name`, `is_admin`, `deleted_at`, `created_at`, and `updated_at`

#### Scenario: Admin reads a non-existent user
- **WHEN** an authenticated admin sends `GET /admin/users/{id}` for an id that does not exist
- **THEN** the system responds with 404

### Requirement: Admin user update
An admin SHALL be able to update any user's `first_name`, `last_name`, and `email`.

#### Scenario: Admin updates another user's name
- **WHEN** an authenticated admin sends `PATCH /admin/users/{id}` with a new `first_name` and/or `last_name` for an existing user
- **THEN** the system persists the change and returns the updated profile

#### Scenario: Admin changes a user's email to one already in use
- **WHEN** an authenticated admin sends `PATCH /admin/users/{id}` with an `email` already registered to a different account
- **THEN** the system rejects the request with 409 and makes no change

#### Scenario: Non-admin attempts an admin update
- **WHEN** an authenticated, non-admin user sends `PATCH /admin/users/{id}` for any id, including their own
- **THEN** the system responds with 403 and makes no change

#### Scenario: Admin attempts to update an already-deactivated user
- **WHEN** an authenticated admin sends `PATCH /admin/users/{id}` for a user whose account already has `deleted_at` set
- **THEN** the system rejects the request with 409 and makes no change — distinct from 404, since the id does exist

### Requirement: Admin user deactivation
An admin SHALL be able to deactivate (soft-delete) any user account.

#### Scenario: Admin deactivates another user's account
- **WHEN** an authenticated admin sends `DELETE /admin/users/{id}` for an existing, active user
- **THEN** the system sets `deleted_at` on that account, and all of that user's outstanding refresh tokens stop working

#### Scenario: Non-admin attempts an admin deactivation
- **WHEN** an authenticated, non-admin user sends `DELETE /admin/users/{id}` for any id
- **THEN** the system responds with 403 and makes no change

#### Scenario: Admin attempts to deactivate an already-deactivated user
- **WHEN** an authenticated admin sends `DELETE /admin/users/{id}` for a user whose account already has `deleted_at` set
- **THEN** the system rejects the request with 409 and makes no further change — distinct from 404, since the id does exist

### Requirement: Deactivated accounts cannot authenticate
A user whose account has been soft-deleted SHALL be treated as unable to authenticate.

#### Scenario: Deactivated user attempts signin
- **WHEN** a user with `deleted_at` set submits valid credentials to `POST /auth/signin`
- **THEN** the system rejects the request the same way it rejects invalid credentials, and issues no tokens

#### Scenario: Deactivated user's refresh token is used
- **WHEN** a refresh token belonging to a user with `deleted_at` set is submitted to `POST /auth/refresh`
- **THEN** the system rejects the request and issues no new token pair
