"""
Business-rule violations of the `users` domain.

Each one carries its default kind and message key (`core.errors.DomainError`)
and is mapped to HTTP centrally. A view overrides the default only where the
same error means something else in its context (e.g. `change-password`
reports any `InvalidPasswordError` as "wrong current password").
"""

from core.errors import DomainError, ErrorKind
from core.messages import ErrorMessages


class UserServiceError(DomainError):
    """Base of the `users` business-rule errors."""


class EmailAlreadyExistsError(UserServiceError):
    """The email is already registered."""

    field = "email"
    message_key = ErrorMessages.AUTH_EMAIL_ALREADY_REGISTERED


class UsernameAlreadyExistsError(UserServiceError):
    """The username is already registered."""


class InvalidPasswordError(UserServiceError):
    """The password is wrong, or does not meet the requirements."""


class InvalidTokenError(UserServiceError):
    """The reset token is invalid, expired or already used."""

    message_key = ErrorMessages.AUTH_INVALID_RESET_TOKEN


class InvalidTimeoutError(UserServiceError):
    """The inactivity timeout is outside 60-3600 seconds."""

    field = "timeout"
    message_key = ErrorMessages.USER_TIMEOUT_INVALID


class InvalidPlanError(UserServiceError):
    """The plan type is not one of `PlanType`."""

    message_key = ErrorMessages.SUBSCRIPTION_ERROR


class CompanyAlreadyActiveError(UserServiceError):
    """The company is already active (the approve view answers 200 for it)."""

    kind = ErrorKind.CONFLICT


class CompanyUndeletableError(UserServiceError):
    """The platform's own company cannot be deleted."""

    kind = ErrorKind.FORBIDDEN
    message_key = ErrorMessages.COMPANY_SUPER_ADMIN_UNDELETABLE
