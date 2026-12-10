"""
The read side (ADR 0018): reads ONLY read models, never the event store.
The outbox is read for one thing: telling the client how far behind the
asynchronous timeline is.
"""

from django.db.models import QuerySet

from payroll_lifecycle.infrastructure import outbox
from payroll_lifecycle.infrastructure.event_store import stream_id_for
from payroll_lifecycle.infrastructure.models import PayrollTimelineEntry
from site_manage.integration import get_payroll_lifecycle_snapshot


def payroll_visible_to_company(*, company_id: int, payroll_id: int) -> bool:
    """The payroll exists and belongs to the company."""
    return (
        get_payroll_lifecycle_snapshot(company_id=company_id, payroll_id=payroll_id)
        is not None
    )


def timeline_for_payroll(*, company_id: int, payroll_id: int) -> QuerySet[PayrollTimelineEntry]:
    """The payroll's history, oldest first, scoped to the company."""
    return PayrollTimelineEntry.objects.filter(
        company_id=company_id, payroll_id=payroll_id
    ).order_by("version")


def timeline_pending_count(*, company_id: int, payroll_id: int) -> int:
    """
    How many of the payroll's events the timeline does not show yet.
    0 means the timeline is up to date (eventual consistency, made visible).
    """
    return outbox.pending_count_for_stream(
        stream_id=stream_id_for(payroll_id), company_id=company_id
    )


def outbox_stats() -> outbox.OutboxStats:
    return outbox.stats()
