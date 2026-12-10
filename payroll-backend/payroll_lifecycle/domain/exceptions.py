"""
Errors of the event-sourced lifecycle (ADR 0018).

An illegal transition is still `site_manage.domain.exceptions.PayrollTransitionError`:
the rule lives in `site_manage.domain.payroll_status`, and so does its error.
"""

from core.errors import DomainError, ErrorKind
from core.messages import ErrorMessages


class ConcurrencyConflictError(DomainError):
    """
    Another command appended to the same stream between our read and our
    write: the expected version is taken (optimistic concurrency).
    """

    kind = ErrorKind.CONFLICT
    message_key = ErrorMessages.PAYROLL_CONCURRENT_UPDATE


class LifecycleNotStartedError(Exception):
    """
    A command was decided on an empty stream. A programming error: the
    handler must bootstrap the stream (`LifecycleImported`) first.
    """
