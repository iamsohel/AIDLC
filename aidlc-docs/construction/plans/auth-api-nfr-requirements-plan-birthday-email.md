# NFR Requirements Plan — Birthday Wish Email (unit: auth-api)

## Plan Steps

- [ ] Generate `nfr-requirements.md` additions — security, reliability, observability for the new job and SMTP integration
- [ ] Generate `tech-stack-decisions.md` additions — SMTP client library, scheduler library, timezone handling
- [ ] Validate against `application-design/` (EmailSender, BirthdayEmailJob, BirthdayScheduler) and `functional-design/` (BR-17..BR-22) for this increment

## Context Notes

- Project is already on Python 3.12 (original `tech-stack-decisions.md`), so the stdlib `zoneinfo` module is available for Asia/Dhaka timezone resolution — no new dependency needed for that specific concern, so it isn't asked as a question below.
- Performance/Scalability/Availability are already N/A project-wide (local-dev-only, no SLA — see original `nfr-requirements.md`); this increment inherits that scope rather than reopening it.

## Questions

### Question 1

Which SMTP client library should `EmailSender` use?

A) `aiosmtplib` — native async SMTP client, no threadpool needed, fits the project's fully-async architecture directly

B) Standard library `smtplib` (synchronous) offloaded via `asyncio.to_thread` — consistent with how `bcrypt` (also sync/blocking) is already handled in `PasswordUtils`, no new third-party dependency

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2

Which scheduler library should `BirthdayScheduler` use to trigger the daily 00:00 Asia/Dhaka job?

A) `APScheduler` (`AsyncIOScheduler` with a cron trigger) — mature, widely used, handles timezone-aware cron scheduling natively

B) A minimal custom loop (e.g. an `asyncio` task that sleeps until the next midnight and re-schedules itself) — no new dependency, but more custom code to maintain

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

What should happen if SMTP configuration (`SMTP_HOST`, etc.) is missing/unset when the app starts, e.g. in a local-dev environment where no real mail server is configured?

A) Fail fast at startup — refuse to start the scheduler (or the whole app) if SMTP config is incomplete, forcing explicit configuration before this feature can run at all

B) Start normally, but `EmailSender.send` fails per-recipient at send time (caught by BR-21's failure isolation, logged, run continues) — the app and its other features are unaffected either way

C) Fall back to DEV-MODE logging (log "would send email to X" instead of raising) when SMTP config is absent, mirroring the existing password-reset dev-mode pattern, so the feature is exercisable locally without real SMTP credentials

X) Other (please describe after [Answer]: tag below)

[Answer]: A
