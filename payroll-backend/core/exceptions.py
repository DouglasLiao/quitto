"""
core/exceptions.py — unified DRF error envelope.

Every API error is normalized to a single shape so the frontend has one
contract to parse:

    {
      "error": {
        "code": "<machine code>",          # validation_error | not_authenticated
                                            # | permission_denied | not_found
                                            # | throttled | server_error | error
        "message": "<human-readable>",
        "field_errors": {"<field>": ["<msg>", ...]}   # {} when there are none
      }
    }
"""

import logging

from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from core.errors import DomainError, ErrorKind
from core.messages import ErrorMessages

logger = logging.getLogger(__name__)

# Maps the HTTP status DRF resolved to a stable machine code.
_STATUS_CODE = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "not_authenticated",
    status.HTTP_403_FORBIDDEN: "permission_denied",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_409_CONFLICT: "conflict",
    status.HTTP_429_TOO_MANY_REQUESTS: "throttled",
}

_DEFAULT_MESSAGE = {
    "validation_error": ErrorMessages.VALIDATION_ERROR,
    "not_authenticated": ErrorMessages.NOT_AUTHENTICATED,
    "permission_denied": ErrorMessages.PERMISSION_DENIED,
    "not_found": ErrorMessages.NOT_FOUND,
    "method_not_allowed": ErrorMessages.METHOD_NOT_ALLOWED,
    "conflict": ErrorMessages.CONFLICT,
    "throttled": ErrorMessages.THROTTLED,
    "server_error": ErrorMessages.SERVER_ERROR,
    "error": ErrorMessages.GENERIC,
}


def _normalize_detail(data):
    """Split a DRF error body into (message, field_errors)."""
    field_errors = {}
    message = None

    if isinstance(data, dict):
        # A legacy/custom envelope already using {"error"/"detail"/"message": ...}
        for key in ("detail", "message", "error"):
            if key in data and isinstance(data[key], str):
                message = data[key]
                break
        for field, value in data.items():
            if field in ("detail", "message", "error"):
                continue
            if isinstance(value, (list, tuple)):
                field_errors[field] = [str(v) for v in value]
            else:
                field_errors[field] = [str(value)]
    elif isinstance(data, (list, tuple)):
        field_errors["non_field_errors"] = [str(v) for v in data]
    elif data is not None:
        message = str(data)

    return message, field_errors


def _to_api_exception(exc: DomainError) -> APIException:
    """Translate a business-rule violation into the matching DRF exception."""
    if exc.field:
        return ValidationError({exc.field: [exc.message_key]})
    return {
        ErrorKind.FORBIDDEN: PermissionDenied,
        ErrorKind.NOT_FOUND: NotFound,
        ErrorKind.CONFLICT: ConflictError,
    }.get(exc.kind, ValidationError)(exc.message_key)


def custom_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        # The free text is for operators; the client only sees the key.
        logger.info("Domain rule refused the request: %s (%s)", type(exc).__name__, exc)
        exc = _to_api_exception(exc)

    response = drf_exception_handler(exc, context)

    if response is None:
        # Unhandled exception → 500 without leaking internals.
        logger.error("Unhandled API exception", exc_info=exc)
        return Response(
            {
                "error": {
                    "code": "server_error",
                    "message": _DEFAULT_MESSAGE["server_error"],
                    "field_errors": {},
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = _STATUS_CODE.get(response.status_code, "error")
    message, field_errors = _normalize_detail(response.data)

    if not message:
        # Prefer a non_field_errors message if present, else a code default.
        nfe = field_errors.get("non_field_errors")
        message = nfe[0] if nfe else _DEFAULT_MESSAGE.get(code, _DEFAULT_MESSAGE["error"])

    # Throttled responses expose the wait time via Retry-After.
    if code == "throttled":
        message = _DEFAULT_MESSAGE["throttled"]

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "field_errors": field_errors,
        }
    }
    return response


class ConflictError(APIException):
    """409: the request clashes with the resource's current state."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
