# Requirements Clarification Questions — Birthday Wish Email Feature

Please answer each question by filling in the letter choice after the `[Answer]:` tag. If none of the options match, choose the last option (Other) and describe your preference. Let me know when you're done.

## Question 1

The `User` model currently has no birth date field. How should we capture it?

A) Add a new `date_of_birth` field to the existing `User` table (nullable, optional to set)

B) Add a new `date_of_birth` field to the existing `User` table and require it at signup going forward

C) Store it in a separate new table linked to `User` (e.g. for future profile-related fields)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 2

The app currently has no real email-sending integration — password reset only logs the token in DEV-MODE (`app/auth/service.py`). What should actually deliver the birthday email?

A) SMTP via a configured mail server (e.g. `smtplib`/`aiosmtplib` with host/port/credentials in settings) — works with any provider (Gmail, Office365, self-hosted, etc.)

B) A transactional email API/SDK (e.g. SendGrid, AWS SES, Mailgun, Postmark, Resend)

C) Keep it DEV-MODE for now — log "would send email to X" instead of actually sending (matches current password-reset pattern; real delivery added later)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 3

There is no scheduler in the codebase today. How should the "send at 12:00 AM daily" trigger be implemented?

A) In-process scheduler started with the FastAPI app (e.g. APScheduler) — runs a daily job at 00:00, no external infra needed

B) OS-level scheduler (cron / Windows Task Scheduler) invoking a CLI command or script in this repo

C) An internal API endpoint (e.g. `POST /internal/jobs/birthday-emails`) that an external scheduler (cron, cloud scheduler) calls at 00:00

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 4

Which timezone defines "12:00 AM" / "today" for birthday matching?

A) UTC (server time) — simplest, matches the rest of the app's `_utcnow()` convention

B) A single fixed business timezone (e.g. `America/New_York`, `Asia/Dhaka`) regardless of user location

C) Each user's own local timezone (requires storing a timezone/locale per user — not currently modeled)

X) Other (please describe after [Answer]: tag below)

[Answer]: Dhaka bangladesh

## Question 5

Which users should be excluded from the birthday email run?

A) Only soft-deleted users (`deleted_at` is set) — everyone else with a matching birthday gets one

B) Soft-deleted users AND users without a verified/active account status (if such a concept exists)

C) No exclusions beyond having a matching `date_of_birth` and a valid email

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 6

What should the email content look like?

A) A fixed, simple template ("Happy Birthday, {first_name}!") with no per-run configuration

B) A fixed template but personalized with more user details (first name, account age, etc.)

C) A configurable template (subject/body editable via settings or an admin endpoint) without full templating engine

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 7

How should the job handle idempotency/failure (e.g. app restarts mid-run, or the same day's job accidentally runs twice)?

A) Track "already sent today" per user (e.g. a `last_birthday_email_sent_at` field or a log table) so re-runs skip already-emailed users

B) No idempotency tracking — rely on the scheduler firing exactly once per day and accept the small risk of duplicates

C) Idempotency tracking plus retry-with-backoff for individual email send failures, and a summary log of successes/failures for the run

X) Other (please describe after [Answer]: tag below)

[Answer]: A

## Question 8

Should this feature require authentication/authorization (e.g. if exposed as an endpoint per Question 3 option C), or is it purely an internal scheduled job with no HTTP surface?

A) No HTTP endpoint at all — purely an internal scheduled job (only relevant if Q3 = A or B)

B) HTTP endpoint, but restricted to admin/internal callers (e.g. shared secret header or existing `is_admin` auth dependency)

C) HTTP endpoint, publicly callable (not recommended, but included as an option)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
