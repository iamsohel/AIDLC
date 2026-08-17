"""Domain exceptions for the auth feature.

Represent business-rule failures without HTTP concerns (SECURITY-09/15) —
translated to generic HTTP responses by exception_handlers.py.
"""


class AuthError(Exception):
    """Base class for all auth domain exceptions."""


class EmailAlreadyRegisteredError(AuthError):
    """Raised on signup when the (normalized) email is already registered."""


class PasswordPolicyError(AuthError):
    """Raised when a password fails the minimum-length policy (BR-2)."""


class InvalidCredentialsError(AuthError):
    """Raised on signin when email/password verification fails (BR-4). Generic by design."""


class InvalidOrExpiredTokenError(AuthError):
    """Raised for invalid/expired/revoked access or refresh tokens (BR-8, BR-12)."""


class InvalidOrExpiredResetTokenError(AuthError):
    """Raised for invalid/expired/already-used password reset tokens (BR-11)."""


class ForbiddenError(AuthError):
    """Raised when an authenticated user lacks permission for the requested action."""


class EmailAlreadyInUseError(AuthError):
    """Raised when a profile update's email is already registered to a different account."""


class UserNotFoundError(AuthError):
    """Raised when an admin operation targets a user id that does not exist."""


class UserAlreadyDeactivatedError(AuthError):
    """Raised when an admin write operation (update/deactivate) targets a user
    id that exists but is already deactivated. Distinct from UserNotFoundError
    (404): the id is real, the state just doesn't allow this action."""
