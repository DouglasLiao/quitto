"""
The outbox, as the asynchronous projector sees it (ADR 0018, phase 2).

`claim_pending` locks a batch with `FOR UPDATE SKIP LOCKED`: several projector
processes can run at once, and each message goes to exactly one of them per
attempt. A row stays locked until the claiming transaction ends, so a crash
mid-batch simply releases it for the next run.

Why not a "last processed position" checkpoint: `EventRecord.id` comes from a
sequence, and concurrent transactions can commit out of id order. A projector
that remembered "done up to id 42" would skip a 41 that committed later, for
good. Marking each message keeps every event, whatever the commit order.
"""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Min, QuerySet

from payroll_lifecycle.infrastructure.models import OutboxMessage

# After this many failed deliveries a message is parked: it no longer blocks
# or slows the queue, and it stays visible (`--stats`) for someone to inspect.
MAX_ATTEMPTS = 5


def _pending() -> QuerySet[OutboxMessage]:
    return OutboxMessage.objects.filter(processed_at__isnull=True)


def claim_pending(*, batch_size: int) -> list[OutboxMessage]:
    """Lock and return up to `batch_size` deliverable messages, oldest first.

    Must run inside a transaction: the locks live as long as it does.
    """
    return list(
        _pending()
        .filter(attempts__lt=MAX_ATTEMPTS)
        .select_for_update(skip_locked=True, of=("self",))
        .select_related("event")
        .order_by("id")[:batch_size]
    )


def mark_processed(message: OutboxMessage, *, at: datetime) -> None:
    message.attempts += 1
    message.processed_at = at
    message.last_error = ""
    message.save(update_fields=["attempts", "processed_at", "last_error"])


def mark_failed(message: OutboxMessage, *, error: str) -> None:
    message.attempts += 1
    message.last_error = error[:100]
    message.save(update_fields=["attempts", "last_error"])


@dataclass(frozen=True)
class OutboxStats:
    pending: int
    parked: int
    oldest_pending_at: datetime | None


def stats() -> OutboxStats:
    pending = _pending()
    return OutboxStats(
        pending=pending.filter(attempts__lt=MAX_ATTEMPTS).count(),
        parked=pending.filter(attempts__gte=MAX_ATTEMPTS).count(),
        oldest_pending_at=pending.filter(attempts__lt=MAX_ATTEMPTS).aggregate(
            oldest=Min("created_at")
        )["oldest"],
    )


def pending_count_for_stream(*, stream_id: str, company_id: int) -> int:
    """Events of one stream not yet projected (read-your-writes hint)."""
    return _pending().filter(event__stream_id=stream_id, event__company_id=company_id).count()
