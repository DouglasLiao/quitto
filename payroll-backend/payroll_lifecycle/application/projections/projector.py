"""
Projections of the lifecycle (ADR 0018).

- `project` runs inside the command's transaction and updates the ONLY
  synchronous read model, the payroll's status columns. The rest of the system
  enforces rules on that column, so it may never lag.
- The timeline is asynchronous (phase 2): the command leaves one outbox message
  per event, and `async_projector.process_batch` (run by
  `manage.py run_projector`) projects them later.
- `rebuild` throws the timeline away and replays every stream from the event
  store; running it twice gives the same result, which is what proves the read
  side is derived. It does not touch the outbox: a message still pending when
  `rebuild` runs is projected again later, which is a no-op.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from django.db import transaction

from payroll_lifecycle.application.projections import (
    status_projection,
    timeline_projection,
)
from payroll_lifecycle.domain.aggregate import PayrollLifecycle
from payroll_lifecycle.domain.events import RecordedEvent
from payroll_lifecycle.infrastructure.event_store import iter_streams, payroll_id_of


def project(previous: PayrollLifecycle, recorded: Sequence[RecordedEvent]) -> PayrollLifecycle:
    """Apply newly appended events to the synchronous projection; returns the new state."""
    state = previous
    for item in recorded:
        state = state.apply(item.event)
    if recorded:
        status_projection.project(company_id=recorded[-1].company_id, state=state)
    return state


@dataclass(frozen=True)
class RebuildResult:
    streams: int
    events: int
    statuses_projected: int


@transaction.atomic
def rebuild() -> RebuildResult:
    timeline_projection.reset()
    streams = events = statuses = 0
    for stream_id, recorded in iter_streams():
        state = PayrollLifecycle(payroll_id=payroll_id_of(stream_id))
        for item in recorded:
            state = state.apply(item.event)
            timeline_projection.record(item, status_after=state.status or "")
        if recorded and status_projection.project(
            company_id=recorded[-1].company_id, state=state
        ):
            statuses += 1
        streams += 1
        events += len(recorded)
    return RebuildResult(streams=streams, events=events, statuses_projected=statuses)
