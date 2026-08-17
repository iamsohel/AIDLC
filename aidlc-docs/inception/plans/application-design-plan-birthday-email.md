# Application Design Plan — Birthday Wish Email (Feature Increment)

## Plan Steps

- [ ] Generate `components.md` additions — new components with high-level responsibilities
- [ ] Generate `component-methods.md` additions — method signatures for new components
- [ ] Generate `services.md` additions — orchestration pattern for the new job
- [ ] Generate `component-dependency.md` additions — dependency/communication relationships
- [ ] Update consolidated `application-design.md`
- [ ] Validate design completeness and consistency with `requirements.md` FR-10..FR-14 / NFR-6..NFR-9

## Context Notes (from codebase inspection)

- The existing `app/users` module already exposes a self-service profile update path: `PATCH /users/me` → `UserService.update_own_profile` → `UserUpdateRequest` schema. This is a natural place to let users set `date_of_birth`, if desired.
- No `lifespan` context manager currently exists in `app/main.py` — one will need to be added regardless of the answers below, to start/stop the scheduler cleanly. This is a standard implementation detail, not asked as a question.
- Existing design precedent (per the original `services.md`): this project favors a **single orchestration component** per feature area (e.g., `AuthService`) over many small specialized services.

## Questions

### Question 1

Where should the new birthday-email components (email sender, scheduled job) live?

A) New top-level `app/notifications/` package — dedicated home for email-sending + the scheduled job, decoupled from `auth`/`users`

B) Inside the existing `app/auth` package, alongside `AuthService` (matches this project's existing single-package organization style)

C) Split: a general `EmailSender` in a new `app/email/` package, but the birthday-matching/scheduling logic lives in `app/users` (since it queries the `User` entity)

X) Other (please describe after [Answer]: tag below)

[Answer]: B

### Question 2

Should `date_of_birth` be settable via the existing self-service profile update path?

A) Yes — add `date_of_birth` to `UserUpdateRequest`/`UserProfile` and extend `UserService.update_own_profile`/`UserRepository.update_profile`, so users can set/change it via `PATCH /users/me` (consistent with how `first_name`/`last_name`/`email` already work)

B) No — only add it at the DB/model level for now; no way to set it via any API in this scope

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

Should the email-sending component be general-purpose or birthday-specific?

A) General-purpose `EmailSender` utility (send subject + body + recipient over SMTP) — the birthday job is just one caller today; this also opens the door to later replacing the DEV-MODE password-reset logging with real email through the same component, without a redesign

B) Birthday-specific email sender — no attempt to generalize beyond this feature's immediate needs

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4

How should the scheduled job and the "find today's birthday users" query logic be structured?

A) Single `BirthdayEmailJob` component that both queries matching users (via `UserRepository`) and orchestrates sending — matches this project's existing "single orchestrator per feature" precedent (`AuthService`)

B) Split into a `BirthdayQueryService` (pure query: find today's birthday users, apply exclusions) and a separate `BirthdayEmailJob` (orchestrator that calls the query service + `EmailSender` + records idempotency) — clearer separation of concerns

X) Other (please describe after [Answer]: tag below)

[Answer]: A
