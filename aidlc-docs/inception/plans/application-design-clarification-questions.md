# Application Design Clarification Questions

I detected an ambiguity in your response that needs clarification before generating the design artifacts.

## Ambiguity 1: Database Access Style (Question 5)

Your response to Question 5 ("Should database access be synchronous or asynchronous?") was **"A with threadpool support"**.

- Option A was "Fully async — `asyncpg` + async SQLAlchemy, matching FastAPI's native async request handling"
- Option B was "Synchronous — standard SQLAlchemy session, run via FastAPI's threadpool support for sync routes"

"Threadpool support" is specifically the mechanism FastAPI uses for **sync** route handlers, so combining it with "A" (fully async) is ambiguous — it could mean two different architectures.

### Clarification Question 1

What exactly should the async/threadpool mix be?

A) Fully async everywhere for I/O (routes, DB access via `asyncpg`/async SQLAlchemy), **except** the bcrypt password hashing/verification calls specifically — since `bcrypt` itself is a synchronous, CPU-bound library, those specific calls are offloaded to a threadpool (e.g. `asyncio.to_thread` / `run_in_executor`) so they don't block the event loop. Everything else (DB queries, JWT operations) stays fully async.

B) Fully async for DB/I/O, and additionally other potentially slow or blocking service methods (not just hashing) should generally run in a threadpool as a broader pattern, not limited to bcrypt.

C) On reflection, prefer fully synchronous DB access (SQLAlchemy sync session) with routes defined as regular `def` (not `async def`), relying entirely on FastAPI's built-in threadpool to run them off the event loop — this was really Option B from Question 5, not a hybrid.

D) Other (please describe after [Answer]: tag below)

[Answer]: B

---

**Instructions**: Please fill in the letter choice after the `[Answer]:` tag. If none of the options match, choose "Other" and describe. Let me know when you're done.
