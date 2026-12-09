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
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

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
    "validation_error": "Invalid data.",
    "not_authenticated": "Authentication required.",
    "permission_denied": "You do not have permission to perform this action.",
    "not_found": "Resource not found.",
    "method_not_allowed": "Method not allowed.",
    "conflict": "Conflict with the resource's current state.",
    "throttled": "Too many requests. Please try again later.",
    "server_error": "Internal error. Please try again.",
    "error": "An error occurred.",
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


def custom_exception_handler(exc, context):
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
    if code == "throttled" and getattr(response, "headers", None):
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            message = f"{_DEFAULT_MESSAGE['throttled']} ({retry_after}s)"

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "field_errors": field_errors,
        }
    }
    return response
