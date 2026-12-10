"""
The facts of a payroll's lifecycle (ADR 0018).

An event says what HAPPENED, in the past tense, and carries only what the
aggregate needs to rebuild its state. Events are never changed once stored: a
new shape means a new `schema_version` and an upcaster in
`infrastructure/serialization.py`.

Pure Python: no Django, no ORM.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class LifecycleImported:
    """
    The stream started from a payroll that existed before the event store.

    Written once, as the first event, from the row's columns at that moment.
    """

    status: str
    closed_at: datetime | None
    paid_at: datetime | None


@dataclass(frozen=True)
class PayrollClosed:
    """DRAFT -> CLOSED."""

    closed_at: datetime


@dataclass(frozen=True)
class PayrollMarkedPaid:
    """CLOSED -> PAID."""

    paid_at: datetime


@dataclass(frozen=True)
class PayrollReopened:
    """CLOSED -> DRAFT."""

    reopened_at: datetime


Event = LifecycleImported | PayrollClosed | PayrollMarkedPaid | PayrollReopened


@dataclass(frozen=True)
class RecordedEvent:
    """An event as stored: its position in the stream and its metadata."""

    stream_id: str
    version: int
    event: Event
    company_id: int
    actor_id: int | None
    occurred_at: datetime
    global_position: int
