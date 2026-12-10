"""
Event <-> stored row (ADR 0018).

The payload is JSON: datetimes travel as ISO 8601 strings. `schema_version`
is stored with each row; when an event's shape changes, bump the version here
and teach `from_record` to upcast the old payloads. Stored rows are never
rewritten.
"""

from datetime import datetime

from payroll_lifecycle.domain.events import (
    Event,
    LifecycleImported,
    PayrollClosed,
    PayrollMarkedPaid,
    PayrollReopened,
)

# Every value in a payload is an ISO datetime, a status code or null.
EventPayload = dict[str, str | None]

SCHEMA_VERSION = 1


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value is not None else None


def _required_dt(value: str | None) -> datetime:
    if value is None:
        raise ValueError("missing datetime in a stored event")
    return datetime.fromisoformat(value)


def to_record(event: Event) -> tuple[str, int, EventPayload]:
    """(event_type, schema_version, payload) for storage."""
    match event:
        case LifecycleImported(status=status, closed_at=closed_at, paid_at=paid_at):
            payload: EventPayload = {
                "status": status,
                "closed_at": _iso(closed_at),
                "paid_at": _iso(paid_at),
            }
        case PayrollClosed(closed_at=closed_at):
            payload = {"closed_at": _iso(closed_at)}
        case PayrollMarkedPaid(paid_at=paid_at):
            payload = {"paid_at": _iso(paid_at)}
        case PayrollReopened(reopened_at=reopened_at):
            payload = {"reopened_at": _iso(reopened_at)}
        case _:
            raise TypeError(f"unknown event {event!r}")
    return type(event).__name__, SCHEMA_VERSION, payload


def from_record(event_type: str, schema_version: int, payload: EventPayload) -> Event:
    """Rebuild the domain event from a stored row."""
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"no upcaster for {event_type} v{schema_version}")
    match event_type:
        case "LifecycleImported":
            status = payload["status"]
            if status is None:
                raise ValueError("LifecycleImported without a status")
            return LifecycleImported(
                status=status,
                closed_at=_dt(payload["closed_at"]),
                paid_at=_dt(payload["paid_at"]),
            )
        case "PayrollClosed":
            return PayrollClosed(closed_at=_required_dt(payload["closed_at"]))
        case "PayrollMarkedPaid":
            return PayrollMarkedPaid(paid_at=_required_dt(payload["paid_at"]))
        case "PayrollReopened":
            return PayrollReopened(reopened_at=_required_dt(payload["reopened_at"]))
    raise ValueError(f"unknown event type {event_type!r}")
