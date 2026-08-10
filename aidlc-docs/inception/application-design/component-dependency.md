# Component Dependency Matrix — Authentication REST API

## Dependency Matrix

| Component | Depends On |
|---|---|
| `AuthRouter` | `AuthService`, `CurrentUserDependency`, `RateLimiter` |
| `AuthService` | `UserRepository`, `PasswordResetTokenRepository`, `RefreshTokenRepository`, `PasswordUtils`, `JWTUtils`, `AuthExceptions` |
| `CurrentUserDependency` | `JWTUtils`, `UserRepository`, `AuthExceptions` |
| `UserRepository` | Async SQLAlchemy session (`db.py`), `User` ORM model |
| `PasswordResetTokenRepository` | Async SQLAlchemy session (`db.py`), `PasswordResetToken` ORM model |
| `RefreshTokenRepository` | Async SQLAlchemy session (`db.py`), `RefreshToken` ORM model |
| `PasswordUtils` | `bcrypt` library, threadpool executor (`asyncio.to_thread`) |
| `JWTUtils` | JWT library (e.g. `python-jose` / `PyJWT`), app config (signing secret, lifetimes) |
| `RateLimiter` | Rate-limiting library (e.g. `slowapi`), app config (limits) |
| `GlobalExceptionHandlers` | `AuthExceptions` |
| `main.py` | `AuthRouter`, `GlobalExceptionHandlers`, `RateLimiter`, `db.py`, `config.py` |

## Communication Patterns
- **Router → Service**: direct async method calls (in-process, no network hop — single monolithic service)
- **Service → Repositories**: direct async method calls; repositories are injected into `AuthService` via FastAPI's dependency injection at request scope
- **Service → Utility modules**: direct calls; `PasswordUtils` hashing/verification calls are awaited but internally run via threadpool (`asyncio.to_thread`) since bcrypt is blocking/CPU-bound (per Q5)
- **Router → CurrentUserDependency**: FastAPI `Depends()` mechanism, resolved before the route handler body executes
- **Exceptions → HTTP responses**: `AuthService` raises typed `AuthExceptions`; these propagate up through `AuthRouter` and are caught by `GlobalExceptionHandlers` registered on the FastAPI app — routers do not contain their own try/except blocks for domain errors

## Data Flow (illustrative — Signin)

```
Client
  │  POST /auth/signin {email, password}
  ▼
RateLimiter (per-IP/account throttle check)
  ▼
AuthRouter.signin
  ▼
AuthService.signin(email, password)
  │
  ├─▶ UserRepository.get_by_email(email) ──▶ Postgres
  │
  ├─▶ PasswordUtils.verify_password(password, hash)  [threadpool]
  │
  ├─▶ JWTUtils.create_access_token / create_refresh_token
  │
  └─▶ RefreshTokenRepository.create(...) ──▶ Postgres
  ▼
AuthRouter returns TokenPair (200) — or
GlobalExceptionHandlers returns generic 401 (InvalidCredentialsError)
```

## Data Flow (illustrative — Reset Password)

```
Client
  │  POST /auth/reset-password {token, new_password}
  ▼
AuthRouter.reset_password
  ▼
AuthService.reset_password(token, new_password)
  │
  ├─▶ PasswordResetTokenRepository.get_by_token_hash ──▶ Postgres
  │       (raise generic error if missing/expired/used)
  │
  ├─▶ PasswordUtils.hash_password(new_password)  [threadpool]
  │
  ├─▶ UserRepository.update_password_hash ──▶ Postgres
  │
  ├─▶ PasswordResetTokenRepository.mark_used ──▶ Postgres
  │
  └─▶ RefreshTokenRepository.revoke_all_for_user ──▶ Postgres
  ▼
AuthRouter returns generic acknowledgement (200)
```

## Notes
- No inter-service network calls exist — this is a single monolithic FastAPI process, so all "dependencies" above are in-process Python object graphs wired via FastAPI's dependency injection, not network/service-mesh boundaries.
- Async is the default execution mode end-to-end (Q5); the only deliberate threadpool offload is for `bcrypt` calls inside `PasswordUtils`, and any other operation later identified as blocking follows the same general pattern.
