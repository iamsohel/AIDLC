# Functional Design Plan — Birthday Wish Email (unit: auth-api)

## Plan Steps

- [ ] Generate `domain-entities.md` additions — extend `User` with `date_of_birth`, `last_birthday_email_sent_at`
- [ ] Generate `business-rules.md` additions — birthday matching, leap-year handling, idempotency window, `date_of_birth` validation, failure handling
- [ ] Generate `business-logic-model.md` additions — the daily run algorithm as a step-by-step model
- [ ] Validate against `requirements.md` FR-10..FR-14 / NFR-6..NFR-9 and `application-design/` artifacts for this increment

## Questions

### Question 1

A user born on **February 29** (leap day) — in a non-leap year, when should they receive their birthday email?

A) February 28 (most common real-world convention for leap-day birthdays)

B) March 1

C) Skip entirely in non-leap years — only receive an email in actual leap years

X) Other (please describe after [Answer]: tag below)

[Answer]: C

### Question 2

What exactly should "already emailed" (idempotency, FR-12) prevent?

A) More than one email within the same calendar year — i.e. skip a user if `last_birthday_email_sent_at.year == today.year`, regardless of which exact day it was sent (protects against any accidental re-trigger during the year, not just a same-day double-run)

B) Only a same-day double-send — skip a user only if `last_birthday_email_sent_at == today` exactly (a job re-triggered on a _different_ day within the same year would email them again)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3

Should `date_of_birth` have any plausibility validation when set via `PATCH /users/me`?

A) Must not be in the future, and no more than 120 years in the past (basic plausibility check)

B) Must not be in the future only (no lower bound)

C) No validation beyond being a syntactically valid date

X) Other (please describe after [Answer]: tag below)

[Answer]: A
