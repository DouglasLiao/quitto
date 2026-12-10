"""
Phase 2: the transactional outbox and the asynchronous projector.

What these tests pin down is what makes eventual consistency safe: no event
is lost (outbox in the event's transaction), none is projected twice
(idempotent projection), order does not matter (fold up to the version), a
poison message is isolated, a crash only delays, and concurrent workers never
share a message (SKIP LOCKED).
"""

import threading

import pytest
from django.core.management import call_command
from django.db import connection, transaction
from django.utils import timezone

from payroll_lifecycle.application.commands.handlers import LifecycleCommandHandler
from payroll_lifecycle.application.projections import async_projector, timeline_projection
from payroll_lifecycle.application.projections.async_projector import drain, process_batch
from payroll_lifecycle.domain.commands import ClosePayroll, ReopenPayroll
from payroll_lifecycle.domain.events import PayrollClosed
from payroll_lifecycle.domain.exceptions import ConcurrencyConflictError
from payroll_lifecycle.infrastructure import event_store, outbox
from payroll_lifecycle.infrastructure.models import (
    EventRecord,
    OutboxMessage,
    PayrollTimelineEntry,
)
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.domain.exceptions import PayrollTransitionError
from testing.factories import CompanyFactory, PayrollConfigurationFactory, ProviderFactory

pytestmark = pytest.mark.django_db


def _run(company, payroll, *command_types):
    handler = LifecycleCommandHandler(company_id=company.id)
    for command_type in command_types:
        handler.handle(command_type(payroll_id=payroll.id, actor_id=1, at=timezone.now()))


def _timeline(payroll):
    return list(
        PayrollTimelineEntry.objects.filter(payroll_id=payroll.id)
        .order_by("version")
        .values_list("version", "event_type", "status_after")
    )


EXPECTED = [
    (1, "LifecycleImported", "DRAFT"),
    (2, "PayrollClosed", "CLOSED"),
    (3, "PayrollReopened", "DRAFT"),
]


# ── Writing: the outbox lives in the event's transaction ────────────────────


def test_every_appended_event_gets_exactly_one_message(company, draft):
    _run(company, draft, ClosePayroll, ReopenPayroll)

    assert EventRecord.objects.count() == OutboxMessage.objects.count() == 3
    assert set(OutboxMessage.objects.values_list("event_id", flat=True)) == set(
        EventRecord.objects.values_list("id", flat=True)
    )
    assert not OutboxMessage.objects.filter(processed_at__isnull=False).exists()


def test_a_refused_command_leaves_no_message(company, draft):
    with pytest.raises(PayrollTransitionError):
        _run(company, draft, ReopenPayroll)
    assert not OutboxMessage.objects.exists()


def test_a_lost_race_leaves_no_message(company, draft):
    _run(company, draft, ClosePayroll)  # versions 1-2, 2 messages

    with pytest.raises(ConcurrencyConflictError):
        event_store.append(
            stream_id=event_store.stream_id_for(draft.id),
            company_id=company.id,
            actor_id=1,
            events=[PayrollClosed(closed_at=timezone.now())],
            expected_version=1,  # stale: version 2 is taken
            occurred_at=timezone.now(),
        )

    assert OutboxMessage.objects.count() == 2


# ── Projecting: idempotent, order-independent ──────────────────────────────


def test_a_batch_projects_and_marks_the_messages(company, draft):
    _run(company, draft, ClosePayroll, ReopenPayroll)

    result = process_batch()

    assert (result.claimed, result.processed, result.failed) == (3, 3, 0)
    assert _timeline(draft) == EXPECTED
    assert set(OutboxMessage.objects.values_list("attempts", flat=True)) == {1}
    assert not OutboxMessage.objects.filter(processed_at__isnull=True).exists()


def test_a_second_delivery_changes_nothing(company, draft):
    _run(company, draft, ClosePayroll, ReopenPayroll)
    drain()

    # As if the worker crashed after projecting but before marking.
    OutboxMessage.objects.update(processed_at=None)
    result = process_batch()

    assert result.processed == 3
    assert _timeline(draft) == EXPECTED


def test_events_can_be_projected_in_any_order(company, draft):
    _run(company, draft, ClosePayroll, ReopenPayroll)

    for recorded in reversed(event_store.load_stream(event_store.stream_id_for(draft.id))):
        timeline_projection.project(recorded)

    assert _timeline(draft) == EXPECTED


# ── Failing: poison messages and crashes ───────────────────────────────────


def test_a_poison_message_is_isolated_then_parked(company, draft, monkeypatch):
    _run(company, draft, ClosePayroll, ReopenPayroll)
    poisoned = EventRecord.objects.get(version=2).id
    real_project = timeline_projection.project

    def project(recorded):
        if recorded.global_position == poisoned:
            raise ValueError("cannot project this one")
        real_project(recorded)

    monkeypatch.setattr(async_projector.timeline_projection, "project", project)

    first = process_batch()
    assert (first.processed, first.failed) == (2, 1)
    assert [v for v, _, _ in _timeline(draft)] == [1, 3]
    message = OutboxMessage.objects.get(event_id=poisoned)
    assert (message.attempts, message.last_error, message.processed_at) == (1, "ValueError", None)

    for _ in range(outbox.MAX_ATTEMPTS - 1):
        process_batch()
    assert process_batch().claimed == 0  # parked: no longer claimed
    stats = outbox.stats()
    assert (stats.pending, stats.parked) == (0, 1)


def test_a_crash_before_commit_only_delays_the_projection(company, draft, monkeypatch):
    _run(company, draft, ClosePayroll)

    def crash(message, *, at):
        raise RuntimeError("worker killed")

    monkeypatch.setattr(async_projector.outbox, "mark_processed", crash)
    with pytest.raises(RuntimeError):
        process_batch()

    # The batch transaction rolled back: nothing projected, nothing marked.
    assert _timeline(draft) == []
    assert OutboxMessage.objects.filter(processed_at__isnull=True, attempts=0).count() == 2

    monkeypatch.undo()
    assert drain() == 2
    assert [v for v, _, _ in _timeline(draft)] == [1, 2]


# ── Observing: backlog and lag ─────────────────────────────────────────────


def test_stats_report_the_backlog_and_its_age(company, draft):
    assert outbox.stats() == outbox.OutboxStats(pending=0, parked=0, oldest_pending_at=None)
    _run(company, draft, ClosePayroll)

    stats = outbox.stats()
    assert stats.pending == 2
    assert stats.oldest_pending_at is not None

    drain()
    assert outbox.stats().pending == 0


def test_run_projector_once_and_stats(company, draft, capsys):
    _run(company, draft, ClosePayroll)

    call_command("run_projector", "--stats")
    assert "pending=2 parked=0" in capsys.readouterr().out

    call_command("run_projector", "--once")
    assert "Projected 2 events." in capsys.readouterr().out

    call_command("run_projector", "--stats")
    assert "pending=0 parked=0 lag=0s" in capsys.readouterr().out


# ── Scaling out: two workers never share a message ─────────────────────────


@pytest.mark.django_db(transaction=True)
def test_a_second_worker_skips_the_messages_the_first_has_claimed():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    payroll = PayrollService(company=company).create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )
    _run(company, payroll, ClosePayroll)  # 2 messages

    claimed = threading.Event()
    release = threading.Event()
    first_worker_got: list[int] = []

    def first_worker():
        try:
            with transaction.atomic():
                first_worker_got.extend(m.pk for m in outbox.claim_pending(batch_size=10))
                claimed.set()
                release.wait(timeout=10)
        finally:
            connection.close()

    thread = threading.Thread(target=first_worker)
    thread.start()
    assert claimed.wait(timeout=10)

    # The second worker, on another connection, while the first holds its locks.
    with transaction.atomic():
        second_worker_got = outbox.claim_pending(batch_size=10)

    release.set()
    thread.join(timeout=10)

    assert len(first_worker_got) == 2
    assert second_worker_got == []
    # The first worker ended without marking anything: the messages are free again.
    assert process_batch().processed == 2
