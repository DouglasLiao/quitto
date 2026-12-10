"""
The event store: load a stream, append to it (ADR 0018).

Concurrency is optimistic. `append` writes versions
`expected_version + 1 ...`; if another writer already took one of them, the
unique constraint `(stream_id, version)` fails and the caller gets
`ConcurrencyConflictError` (409). Under READ COMMITTED the second writer
waits for the first to commit, then fails: no lost update, no row lock.

Transactional outbox (phase 2): `append` also writes one `OutboxMessage` per
event, in the same savepoint. The asynchronous projector consumes them; since
both rows commit or roll back together, no event is ever lost on its way to
the read models, and no message ever points at an event that did not happen.
"""

from collections.abc import Iterator, Sequence
from datetime import datetime

from django.db import IntegrityError, transaction

from payroll_lifecycle.domain.events import Event, RecordedEvent
from payroll_lifecycle.domain.exceptions import ConcurrencyConflictError
from payroll_lifecycle.infrastructure.models import EventRecord, OutboxMessage
from payroll_lifecycle.infrastructure.serialization import from_record, to_record

STREAM_PREFIX = "payroll-"


def stream_id_for(payroll_id: int) -> str:
    return f"{STREAM_PREFIX}{payroll_id}"


def payroll_id_of(stream_id: str) -> int:
    return int(stream_id.removeprefix(STREAM_PREFIX))


def to_recorded(record: EventRecord) -> RecordedEvent:
    return RecordedEvent(
        stream_id=record.stream_id,
        version=record.version,
        event=from_record(record.event_type, record.schema_version, record.payload),
        company_id=record.company_id,
        actor_id=record.actor_id,
        occurred_at=record.occurred_at,
        global_position=record.id,
    )


def load_stream(stream_id: str, *, up_to_version: int | None = None) -> list[RecordedEvent]:
    """The events of one stream, in version order (optionally up to a version)."""
    records = EventRecord.objects.filter(stream_id=stream_id)
    if up_to_version is not None:
        records = records.filter(version__lte=up_to_version)
    return [to_recorded(record) for record in records.order_by("version")]


def append(
    *,
    stream_id: str,
    company_id: int,
    actor_id: int | None,
    events: Sequence[Event],
    expected_version: int,
    occurred_at: datetime,
) -> list[RecordedEvent]:
    """
    Append `events` after `expected_version`.

    Raises:
        ConcurrencyConflictError: the stream moved past `expected_version`.
    """
    records = []
    for offset, event in enumerate(events, start=1):
        event_type, schema_version, payload = to_record(event)
        records.append(
            EventRecord(
                stream_id=stream_id,
                version=expected_version + offset,
                event_type=event_type,
                schema_version=schema_version,
                payload=payload,
                company_id=company_id,
                actor_id=actor_id,
                occurred_at=occurred_at,
            )
        )
    try:
        # A savepoint, so the failed INSERT does not poison the caller's
        # transaction before the error is raised.
        with transaction.atomic():
            for record in records:
                record.save()
                OutboxMessage.objects.create(event=record, created_at=occurred_at)
    except IntegrityError as exc:
        raise ConcurrencyConflictError(
            f"{stream_id} moved past version {expected_version}"
        ) from exc
    return [to_recorded(record) for record in records]


def iter_streams() -> Iterator[tuple[str, list[RecordedEvent]]]:
    """Every stream, in the global order of its first event (for replay)."""
    stream_ids = (
        EventRecord.objects.filter(version=1).order_by("id").values_list("stream_id", flat=True)
    )
    for stream_id in stream_ids:
        yield stream_id, load_stream(stream_id)
