"""
The asynchronous projector (ADR 0018, phase 2): drains the outbox into the
timeline.

One batch is one transaction:

    claim up to N pending messages (FOR UPDATE SKIP LOCKED)
    for each: project it inside a savepoint
              success -> processed_at = now
              failure -> attempts += 1, last_error = exception class
    commit (releases the locks)

Delivery is at least once. If the process dies before the commit, nothing is
marked and the messages are claimed again; the projection is idempotent, so a
second delivery changes nothing. A message that keeps failing is parked after
`outbox.MAX_ATTEMPTS` and stops being claimed.
"""

import logging
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from payroll_lifecycle.application.projections import timeline_projection
from payroll_lifecycle.infrastructure import outbox
from payroll_lifecycle.infrastructure.event_store import to_recorded

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BatchResult:
    claimed: int
    processed: int
    failed: int


@transaction.atomic
def process_batch(*, batch_size: int = 100) -> BatchResult:
    messages = outbox.claim_pending(batch_size=batch_size)
    processed = failed = 0
    for message in messages:
        try:
            with transaction.atomic():
                timeline_projection.project(to_recorded(message.event))
        except Exception as exc:
            # One poison message must not stop the batch, nor the worker.
            # The savepoint undid its partial writes; record and move on.
            failed += 1
            outbox.mark_failed(message, error=type(exc).__name__)
            logger.warning(
                "[run_projector] outbox message %s failed (attempt %s): %s",
                message.pk,
                message.attempts,
                type(exc).__name__,
            )
            continue
        processed += 1
        outbox.mark_processed(message, at=timezone.now())
    return BatchResult(claimed=len(messages), processed=processed, failed=failed)


def drain(*, batch_size: int = 100) -> int:
    """Process batches until nothing deliverable is left; returns how many were processed."""
    total = 0
    while True:
        result = process_batch(batch_size=batch_size)
        total += result.processed
        if result.claimed == 0 or result.processed == 0:
            return total
