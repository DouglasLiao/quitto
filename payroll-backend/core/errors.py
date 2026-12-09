"""
core/errors.py - the base class for business-rule violations.

A command or a domain function raises a `DomainError` subclass. The subclass
says what kind of failure it is and which message key the client gets; it does
not know about HTTP. `core.exceptions.custom_exception_handler` turns the kind
into a status code, once, for every view - so views no longer wrap commands in
`try/except` just to translate errors, and an unexpected `ValueError` (a bug)
is no longer disguised as a 400.

This module has no Django or DRF imports on purpose: `domain/` may use it.
"""

from core.messages import ErrorMessages


class ErrorKind:
    VALIDATION = "validation"  # 400
    FORBIDDEN = "forbidden"  # 403
    NOT_FOUND = "not_found"  # 404
    CONFLICT = "conflict"  # 409


class DomainError(Exception):
    """
    A business rule refused the operation.

    Subclasses set:
        kind: one of `ErrorKind`.
        message_key: the `error.*` key the client receives.
        field: when set, the error is reported as a field error
            (`{"<field>": [message_key]}`) instead of a general one.

    The constructor's free text is for logs only; it never reaches the client.
    """

    kind: str = ErrorKind.VALIDATION
    message_key: str = ErrorMessages.VALIDATION_ERROR
    field: str | None = None

    def __init__(self, detail: str = "", *, message_key: str | None = None):
        super().__init__(detail or self.__class__.__name__)
        if message_key is not None:
            self.message_key = message_key
