"""
Shared OpenAPI (drf-spectacular) building blocks (B3).

Only documentation lives here: nothing in this module validates or shapes a
real request or response. Views that do not go through a serializer declare
their contract with `@extend_schema(...)` using these helpers, so the published
schema matches what the code returns.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, inline_serializer
from rest_framework import serializers


def message_response(name: str, **extra_fields) -> serializers.Serializer:
    """`{"message": "<success.* key>", ...extra}`: the success body of actions."""
    return inline_serializer(
        name=name,
        fields={"message": serializers.CharField(), **extra_fields},
    )


def file_response(description: str) -> OpenApiResponse:
    """A file download (XLSX, CSV or plain-text receipt)."""
    return OpenApiResponse(response=OpenApiTypes.BINARY, description=description)


def object_response(description: str) -> OpenApiResponse:
    """A JSON object whose nested shape is documented in prose."""
    return OpenApiResponse(response=OpenApiTypes.OBJECT, description=description)
