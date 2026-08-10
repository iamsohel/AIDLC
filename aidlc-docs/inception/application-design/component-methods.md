# Component Methods — Authentication REST API

**Note**: These are high-level method signatures and purposes. Detailed business rules (exact validation logic, edge-case handling) are defined in Functional Design (Construction phase, per-unit).

---

## AuthRouter
| Method (route) | Signature | Purpose |
|---|---|---|
| `signup` | `POST /auth/signup(payload: SignupRequest) -> UserPublic` | Create a new account |
| `signin` | `POST /auth/signin(payload: SigninRequest) -> TokenPair` (rate-limited) | Authenticate and issue tokens |
| `refresh` | `POST /auth/refresh(payload: RefreshRequest) -> TokenPair` | Exchange refresh token for new token pair |
| `forgot_password` | `POST /auth/forgot-password(payload: ForgotPasswordRequest) -> GenericAck` (rate-limited) | Request a password reset |
| `reset_password` | `POST /auth/reset-password(payload: ResetPasswordRequest) -> GenericAck` | Set new password using reset token |
| `get_current_user` | `GET /auth/me(current_user: User = Depends(CurrentUserDependency)) -> UserPublic` | Return authenticated user's profile |
| `logout` | `POST /auth/logout(payload: LogoutRequest, current_user: User = Depends(CurrentUserDependency)) -> GenericAck` | Revoke a refresh token |

---

## AuthService
| Method | Signature | Purpose |
|---|---|---|
| `signup` | `async def signup(email: str, first_name: str, last_name: str, password: str) -> User` | Validate uniqueness/policy, hash password, persist user |
| `signin` | `async def signin(email: str, password: str) -> tuple[str, str]` | Verify credentials, issue (access_token, refresh_token) |
| `refresh_tokens` | `async def refresh_tokens(refresh_token: str) -> tuple[str, str]` | Validate + rotate refresh token, issue new pair |
| `request_password_reset` | `async def request_password_reset(email: str) -> None` | Generate reset token if email exists; always returns identically |
| `reset_password` | `async def reset_password(reset_token: str, new_password: str) -> None` | Validate token, update password, invalidate token + all refresh tokens |
| `get_current_user_profile` | `async def get_current_user_profile(user: User) -> User` | Pass-through/enrichment point for `/auth/me` (kept for symmetry/testability) |
| `logout` | `async def logout(user: User, refresh_token: str) -> None` | Revoke the presented refresh token |

---

## UserRepository
| Method | Signature | Purpose |
|---|---|---|
| `create` | `async def create(email: str, first_name: str, last_name: str, password_hash: str) -> User` | Insert new user row |
| `get_by_email` | `async def get_by_email(email: str) -> User \| None` | Lookup for signin/signup-uniqueness/forgot-password |
| `get_by_id` | `async def get_by_id(user_id: UUID) -> User \| None` | Lookup for token-resolved user |
| `update_password_hash` | `async def update_password_hash(user_id: UUID, new_hash: str) -> None` | Persist new password hash on reset |

---

## PasswordResetTokenRepository
| Method | Signature | Purpose |
|---|---|---|
| `create` | `async def create(user_id: UUID, token_hash: str, expires_at: datetime) -> PasswordResetToken` | Persist new single-use reset token |
| `get_by_token_hash` | `async def get_by_token_hash(token_hash: str) -> PasswordResetToken \| None` | Lookup for reset-password validation |
| `mark_used` | `async def mark_used(token_id: UUID) -> None` | Mark token consumed (single-use enforcement) |

---

## RefreshTokenRepository
| Method | Signature | Purpose |
|---|---|---|
| `create` | `async def create(user_id: UUID, token_identifier: str, expires_at: datetime) -> RefreshToken` | Persist new refresh token record |
| `get_by_identifier` | `async def get_by_identifier(token_identifier: str) -> RefreshToken \| None` | Lookup for refresh/logout validation |
| `revoke` | `async def revoke(token_identifier: str) -> None` | Revoke a single refresh token (logout, rotation) |
| `revoke_all_for_user` | `async def revoke_all_for_user(user_id: UUID) -> None` | Revoke all sessions on password reset (FR-5) |

---

## PasswordUtils
| Method | Signature | Purpose |
|---|---|---|
| `hash_password` | `async def hash_password(plaintext: str) -> str` | bcrypt-hash a password (offloaded to threadpool) |
| `verify_password` | `async def verify_password(plaintext: str, hashed: str) -> bool` | Verify a password against its hash (offloaded to threadpool) |

---

## JWTUtils
| Method | Signature | Purpose |
|---|---|---|
| `create_access_token` | `def create_access_token(user_id: UUID) -> str` | Issue short-lived signed access token |
| `create_refresh_token` | `def create_refresh_token(user_id: UUID) -> tuple[str, str]` | Issue long-lived signed refresh token; returns (token, token_identifier/jti) |
| `decode_access_token` | `def decode_access_token(token: str) -> TokenClaims` | Validate signature/expiry, return claims; raises on failure |
| `decode_refresh_token` | `def decode_refresh_token(token: str) -> TokenClaims` | Validate signature/expiry, return claims; raises on failure |

---

## CurrentUserDependency
| Method | Signature | Purpose |
|---|---|---|
| `__call__` | `async def __call__(authorization: str = Header(...), user_repo: UserRepository = Depends(...)) -> User` | Resolve and return the authenticated user, or raise 401 |

---

## RateLimiter
| Method | Signature | Purpose |
|---|---|---|
| `limit` | `def limit(rule: str) -> Callable` | Decorator/dependency factory applied to `signin` and `forgot_password` routes |

---

## GlobalExceptionHandlers
| Method | Signature | Purpose |
|---|---|---|
| `handle_auth_exception` | `async def handle_auth_exception(request: Request, exc: AuthError) -> JSONResponse` | Map domain exceptions to generic HTTP error responses |
| `handle_unexpected_exception` | `async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse` | Fail-closed handler for unanticipated errors (SECURITY-15) |
