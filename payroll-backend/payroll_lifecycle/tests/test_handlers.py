"""
The write side end to end: stream bootstrap, transitions, tenant scope,
optimistic concurrency, and the synchronous status projection.
"""

import threading

import pytest
from django.db import connection
from django.test import override_settings
from django.utils import timezone

from payroll_lifecycle.application.commands import handlers
from payroll_lifecycle.application.projections.async_projector import drain
from payroll_lifecycle.application.commands.handlers import LifecycleCommandHandler
from payroll_lifecycle.domain.commands import ClosePayroll, MarkPayrollPaid, ReopenPayroll
from payroll_lifecycle.domain.events import LifecycleImported, PayrollClosed
from payroll_lifecycle.domain.exceptions import ConcurrencyConflictError
from payroll_lifecycle.infrastructure import event_store
from payroll_lifecycle.infrastructure.models import (
    EventRecord,
    OutboxMessage,
    PayrollTimelineEntry,
)
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.domain.exceptions import PayrollNotFoundError, PayrollTransitionError
from site_manage.infrastructure.models import Payroll
from testing.factories import CompanyFactory, PayrollConfigurationFactory, ProviderFactory

pytestmark = pytest.mark.django_db


def _stream(payroll):
    return event_store.load_stream(event_store.stream_id_for(payroll.id))


def _cmd(command_type, payroll, actor_id=9):
    return command_type(payroll_id=payroll.id, actor_id=actor_id, at=timezone.now())


def test_the_handler_needs_a_company():
    with pytest.raises(TypeError):
        LifecycleCommandHandler(company_id=None)


def test_first_command_bootstraps_the_stream_from_the_row(company, draft):
    version = LifecycleCommandHandler(company_id=company.id).handle(_cmd(ClosePayroll, draft))

    stream = _stream(draft)
    assert version == 2
    assert stream[0].event == LifecycleImported(status="DRAFT", closed_at=None, paid_at=None)
    assert isinstance(stream[1].event, PayrollClosed)
    assert {r.actor_id for r in stream} == {9}
    assert {r.company_id for r in stream} == {company.id}


def test_the_status_projection_is_written_in_the_same_transaction(company, draft):
    command = _cmd(ClosePayroll, draft)
    LifecycleCommandHandler(company_id=company.id).handle(command)

    draft.refresh_from_db()
    assert draft.status == "CLOSED"
    assert draft.closed_at == command.at


def test_a_full_lifecycle_matches_the_previous_column_semantics(company, draft):
    handler = LifecycleCommandHandler(company_id=company.id)
    for command_type in (ClosePayroll, ReopenPayroll):
        handler.handle(_cmd(command_type, draft))
    draft.refresh_from_db()
    assert (draft.status, draft.closed_at) == ("DRAFT", None)

    handler.handle(_cmd(ClosePayroll, draft))
    paid = _cmd(MarkPayrollPaid, draft)
    handler.handle(paid)

    draft.refresh_from_db()
    assert draft.status == "PAID"
    assert draft.closed_at is not None
    assert draft.paid_at == paid.at
    assert [r.version for r in _stream(draft)] == [1, 2, 3, 4, 5]

    # The timeline is asynchronous: nothing until the projector runs.
    assert not PayrollTimelineEntry.objects.filter(payroll_id=draft.id).exists()
    assert drain() == 5
    assert list(
        PayrollTimelineEntry.objects.filter(payroll_id=draft.id).values_list(
            "event_type", "status_after"
        )
    ) == [
        ("LifecycleImported", "DRAFT"),
        ("PayrollClosed", "CLOSED"),
        ("PayrollReopened", "DRAFT"),
        ("PayrollClosed", "CLOSED"),
        ("PayrollMarkedPaid", "PAID"),
    ]


def test_a_payroll_already_closed_before_the_event_store_keeps_its_state(company, draft):
    closed_at = timezone.now()
    Payroll.objects.filter(pk=draft.pk).update(status="CLOSED", closed_at=closed_at)

    LifecycleCommandHandler(company_id=company.id).handle(_cmd(MarkPayrollPaid, draft))

    imported = _stream(draft)[0].event
    assert imported == LifecycleImported(status="CLOSED", closed_at=closed_at, paid_at=None)
    draft.refresh_from_db()
    assert draft.status == "PAID"


def test_an_illegal_transition_appends_and_projects_nothing(company, draft):
    with pytest.raises(PayrollTransitionError):
        LifecycleCommandHandler(company_id=company.id).handle(_cmd(MarkPayrollPaid, draft))

    assert EventRecord.objects.count() == 0
    assert PayrollTimelineEntry.objects.count() == 0
    assert OutboxMessage.objects.count() == 0
    draft.refresh_from_db()
    assert draft.status == "DRAFT"


def test_another_company_cannot_touch_the_payroll(other_company, draft):
    with pytest.raises(PayrollNotFoundError):
        LifecycleCommandHandler(company_id=other_company.id).handle(_cmd(ClosePayroll, draft))
    assert EventRecord.objects.count() == 0


def test_losing_a_race_is_a_conflict_and_leaves_the_winner_intact(
    company, draft, monkeypatch
):
    handler = LifecycleCommandHandler(company_id=company.id)
    handler.handle(_cmd(ClosePayroll, draft))  # the winner: versions 1-2

    # The loser read everything before the winner committed: an empty stream
    # and the row still in DRAFT.
    stale_snapshot = {"payroll_id": draft.id, "status": "DRAFT", "closed_at": None, "paid_at": None}
    monkeypatch.setattr(handlers.event_store, "load_stream", lambda stream_id: [])
    monkeypatch.setattr(
        handlers, "get_payroll_lifecycle_snapshot", lambda **kwargs: stale_snapshot
    )
    with pytest.raises(ConcurrencyConflictError):
        handler.handle(_cmd(ClosePayroll, draft))

    monkeypatch.undo()
    assert [r.version for r in _stream(draft)] == [1, 2]
    assert OutboxMessage.objects.filter(event__stream_id=f"payroll-{draft.id}").count() == 2


def test_command_for_maps_the_public_action_names(draft):
    assert isinstance(handlers.command_for("close", payroll_id=draft.id, actor_id=1), ClosePayroll)
    assert isinstance(
        handlers.command_for("mark-paid", payroll_id=draft.id, actor_id=1), MarkPayrollPaid
    )
    assert isinstance(handlers.command_for("reopen", payroll_id=draft.id, actor_id=1), ReopenPayroll)
    assert handlers.command_for("approve", payroll_id=draft.id, actor_id=1) is None


@override_settings(PAYROLL_LIFECYCLE_EVENT_SOURCED=True)
def test_the_old_transition_path_refuses_while_the_stream_is_the_truth(company, draft):
    with pytest.raises(RuntimeError, match="payroll_lifecycle"):
        PayrollService(company=company).close_payroll(draft.id)
    draft.refresh_from_db()
    assert draft.status == "DRAFT"


@pytest.mark.django_db(transaction=True)
def test_a_real_race_between_two_connections_has_exactly_one_winner(monkeypatch):
    """
    Two threads, two database connections, no mocks of the store: a barrier
    holds both right after they read the stream, so both decide on the same
    version. The unique (stream_id, version) lets one commit and makes the
    other fail with a conflict.
    """
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    payroll = PayrollService(company=company).create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )
    barrier = threading.Barrier(2, timeout=10)
    real_append = event_store.append

    def append_after_both_have_read(**kwargs):
        barrier.wait()
        return real_append(**kwargs)

    monkeypatch.setattr(handlers.event_store, "append", append_after_both_have_read)
    outcomes: list[str] = []

    def close():
        try:
            LifecycleCommandHandler(company_id=company.id).handle(_cmd(ClosePayroll, payroll))
            outcomes.append("won")
        except ConcurrencyConflictError:
            outcomes.append("conflict")
        finally:
            connection.close()

    threads = [threading.Thread(target=close) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)

    assert sorted(outcomes) == ["conflict", "won"]
    assert [r.version for r in _stream(payroll)] == [1, 2]
    payroll.refresh_from_db()
    assert payroll.status == "CLOSED"
