# NFR Design Plan — Birthday Wish Email (unit: auth-api)

## Plan Steps

- [ ] Generate `nfr-design-patterns.md` additions — resilience, performance, security patterns for the new job
- [ ] Generate `logical-components.md` additions — scheduler config, SMTP client config, DB index decision, job-run correlation logging
- [ ] Note the now-stale "no background job runner" line in the original `logical-components.md` (superseded by this increment)

## Questions

### Question 1 (Resilience Pattern)

If the app is down/restarting at exactly 00:00 Asia/Dhaka (the scheduled trigger time), what should happen to that day's run?

A) Best-effort catch-up — configure APScheduler's `misfire_grace_time` so a missed trigger still runs as soon as the app is back up, as long as it's still the same calendar day

B) No catch-up — a missed trigger is simply skipped; only the next day's regular scheduled run executes (matches the assumption already noted in `nfr-requirements.md` Reliability, being formalized here)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 2 (Logical Components / Performance Pattern)

Should a database index support the birthday-matching query (`UserRepository.get_birthday_matches`)?

A) Add a plain B-tree index on `date_of_birth` — standard practice for a column used in query filtering, even though month/day matching means the index won't fully eliminate scanning

B) No new index — rely on a full table scan; acceptable given the project's local-dev/demo scale and existing "correctness first" performance stance (no formal throughput targets)

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 3 (Security / Observability Pattern)

Should the daily job run use a per-run correlation ID (mirroring the existing request-ID pattern used for HTTP requests)?

A) Yes — generate a `job_run_id` (UUID) once per run, included on every log line for that run (matched/sent/failed events), via the same logging-filter mechanism as the existing Request-ID Middleware

B) No — plain log lines without a correlation ID; the job runs once a day with low log volume, a correlation ID isn't needed to make sense of a single run's logs

X) Other (please describe after [Answer]: tag below)

[Answer]: A

### Question 4 (Resilience Pattern)

Should `EmailSender`/`BirthdayEmailJob` reuse a single SMTP connection across all sends in one run, or open/close a connection per email?

A) Open one SMTP connection per run, reuse it for every send in that run — more efficient, standard practice for batch sends

B) Open/close a new SMTP connection per individual email — simpler code, avoids any long-lived-connection edge cases (e.g. a mail server's idle-connection timeout mid-run), at the cost of more connection overhead

X) Other (please describe after [Answer]: tag below)

[Answer]: A
