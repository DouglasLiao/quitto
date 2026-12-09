"""
Business-rule violations of the payroll domain.

Each one declares its kind and message key (see `core.errors.DomainError`);
the API maps them centrally. None of them reaches the client with its free
text, which stays in the logs.
"""

from core.errors import DomainError, ErrorKind
from core.messages import ErrorMessages


class PayrollNotFoundError(DomainError):
    """No payroll with that id inside the caller's company."""

    kind = ErrorKind.NOT_FOUND
    message_key = ErrorMessages.PAYROLL_NOT_FOUND


class ProviderNotFoundError(DomainError):
    """No provider with that id inside the caller's company."""

    kind = ErrorKind.NOT_FOUND
    message_key = ErrorMessages.PROVIDER_NOT_FOUND


class PayrollAlreadyExistsError(DomainError):
    """The provider already has a payroll for that month."""

    kind = ErrorKind.CONFLICT
    message_key = ErrorMessages.PAYROLL_ALREADY_EXISTS


class PayrollNotEditableError(DomainError):
    """Only a DRAFT payroll can be recalculated."""

    kind = ErrorKind.CONFLICT
    message_key = ErrorMessages.PAYROLL_EDIT_ONLY_DRAFT


class PayrollNotDeletableError(DomainError):
    """Only a DRAFT payroll can be deleted."""

    kind = ErrorKind.CONFLICT
    message_key = ErrorMessages.PAYROLL_DELETE_ONLY_DRAFT


class PayrollTransitionError(DomainError):
    """The requested status change is not allowed from the current status."""

    kind = ErrorKind.CONFLICT
    message_key = ErrorMessages.PAYROLL_INVALID_TRANSITION


class InvalidPayrollInputError(DomainError, ValueError):
    """
    The payroll's input values are inconsistent (e.g. an advance above the
    monthly value, a field that cannot be edited).

    Also a `ValueError`, because the pure calculator raised `ValueError` before
    this hierarchy existed and its callers may still expect it.
    """

    kind = ErrorKind.VALIDATION
    message_key = ErrorMessages.PAYROLL_OPERATION_FAILED


class ProviderLimitReachedError(DomainError):
    """The company has no active plan, or its plan is full."""

    kind = ErrorKind.VALIDATION
    message_key = ErrorMessages.PROVIDER_LIMIT_REACHED


class DefaultTemplateImmutableError(DomainError):
    """The system default template (`is_default=True`) cannot be edited."""

    kind = ErrorKind.FORBIDDEN
    message_key = ErrorMessages.TEMPLATE_DEFAULT_IMMUTABLE


class DefaultTemplateUndeletableError(DomainError):
    """The system default template (`is_default=True`) cannot be deleted."""

    kind = ErrorKind.FORBIDDEN
    message_key = ErrorMessages.TEMPLATE_DEFAULT_UNDELETABLE


class ReportUnavailableError(DomainError, ValueError):
    """
    The monthly report cannot be built for that input: no month, a malformed
    month, or a month that has not ended yet. A client error (400); it used to
    answer 500.
    """

    kind = ErrorKind.VALIDATION
    message_key = ErrorMessages.REPORT_GENERATION_FAILED


class InvalidPeriodDateError(DomainError, ValueError):
    """A dashboard `start_date`/`end_date` is not in `YYYY-MM-DD` format."""

    kind = ErrorKind.VALIDATION
    message_key = ErrorMessages.INVALID_DATE_FORMAT
