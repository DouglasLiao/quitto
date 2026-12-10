"""
Timeline projection: one `PayrollTimelineEntry` per event (ADR 0018).

Asynchronous since phase 2: fed by the outbox through `run_projector`, so it
is eventually consistent. Two properties make that safe:

- **Idempotent.** The entry is keyed by its event (`OneToOne`); projecting an
  event again, after a crash or a redelivery, inserts nothing.
- **Order-independent.** `status_after` is computed by folding the stream up to
  the event's version, not from whatever the projector saw last, so events can
  be projected in any order and by several workers.
"""

from payroll_lifecycle.domain.aggregate import PayrollLifecycle
from payroll_lifecycle.domain.events import RecordedEvent
from payroll_lifecycle.infrastructure.event_store import load_stream, payroll_id_of
from payroll_lifecycle.infrastructure.models import PayrollTimelineEntry


def record(recorded: RecordedEvent, *, status_after: str) -> None:
    """Insert the entry for `recorded`; a no-op if it is already there."""
    PayrollTimelineEntry.objects.bulk_create(
        [
            PayrollTimelineEntry(
                event_id=recorded.global_position,
                payroll_id=payroll_id_of(recorded.stream_id),
                company_id=recorded.company_id,
                version=recorded.version,
                event_type=type(recorded.event).__name__,
                status_after=status_after,
                actor_id=recorded.actor_id,
                occurred_at=recorded.occurred_at,
            )
        ],
        ignore_conflicts=True,
    )


def project(recorded: RecordedEvent) -> None:
    """Project one event on its own, whatever has been projected before."""
    history = load_stream(recorded.stream_id, up_to_version=recorded.version)
    state = PayrollLifecycle.from_events(
        payroll_id_of(recorded.stream_id), [item.event for item in history]
    )
    record(recorded, status_after=state.status or "")


def reset() -> int:
    """Delete every entry (the read model is disposable). Returns the count."""
    deleted, _ = PayrollTimelineEntry.objects.all().delete()
    return deleted
