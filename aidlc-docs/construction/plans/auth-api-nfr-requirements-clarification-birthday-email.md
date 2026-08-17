# NFR Requirements Clarification — Birthday Wish Email (unit: auth-api)

## Ambiguity 1: "Fail fast" scope (Q3 = A)

Question 3's option A was worded ambiguously — it offered "refuse to start the scheduler (**or** the whole app)" as if those were the same choice, but they have very different consequences:

- If the **whole app** refuses to start without SMTP config, then every existing feature (signup, signin, password reset, etc.) becomes unusable in any environment that hasn't configured SMTP yet — including local dev machines that never needed SMTP before this feature existed.
- If only the **scheduler** refuses to start, the rest of the app (all existing auth-api endpoints) keeps working normally; only the birthday-email job is disabled until SMTP is configured.

### Clarification Question 1

Which scope should "fail fast" apply to?

A) Scheduler-only — if SMTP config is incomplete, log a clear startup warning and skip starting `BirthdayScheduler`; the rest of the app (all existing auth endpoints) starts and runs normally

B) Whole app — if SMTP config is incomplete, the FastAPI app itself refuses to start at all (raises during startup/lifespan), consistent with treating SMTP as a hard required dependency like the database connection

X) Other (please describe after [Answer]: tag below)

[Answer]: B
