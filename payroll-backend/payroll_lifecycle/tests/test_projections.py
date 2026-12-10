"""
The read side is derived: rebuilding it from the events gives the same result,
however often it runs and whatever happened to the read models meanwhile.
"""

import pytest
from django.core.management import call_command
from django.utils import timezone

from payroll_lifecycle.application.commands.handlers import LifecycleCommandHandler
from payroll_lifecycle.application.projections.async_projector import drain
from payroll_lifecycle.application.projections.projector import rebuild
from payroll_lifecycle.domain.commands import ClosePayroll, MarkPayrollPaid, ReopenPayroll
from payroll_lifecycle.infrastructure.models import EventRecord, PayrollTimelineEntry
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.infrastructure.models import Payroll

pytestmark = pytest.mark.django_db


def _run(company, payroll, *command_types):
    handler = LifecycleCommandHandler(company_id=company.id)
    for command_type in command_types:
        handler.handle(command_type(payroll_id=payroll.id, actor_id=1, at=timezone.now()))


def _timeline():
    return list(
        PayrollTimelineEntry.objects.order_by("event_id").values_list(
            "event_id", "payroll_id", "company_id", "version", "event_type", "status_after"
        )
    )


def _lifecycle_columns():
    return list(Payroll.objects.order_by("pk").values_list("pk", "status", "closed_at", "paid_at"))


@pytest.fixture
def history(company, other_company, make_draft):
    a = make_draft(company, "01/2026")
    b = make_draft(company, "02/2026")
    c = make_draft(other_company, "01/2026")
    _run(company, a, ClosePayroll, MarkPayrollPaid)
    _run(company, b, ClosePayroll, ReopenPayroll)
    _run(other_company, c, ClosePayroll)
    drain()  # the live timeline, as the asynchronous projector built it
    return a, b, c


def test_rebuild_reproduces_the_live_projections(history):
    timeline, columns = _timeline(), _lifecycle_columns()

    # Damage both read models.
    PayrollTimelineEntry.objects.all().delete()
    Payroll.objects.update(status="DRAFT", closed_at=None, paid_at=None)

    result = rebuild()

    assert (result.streams, result.events, result.statuses_projected) == (3, 8, 3)
    assert _timeline() == timeline
    assert _lifecycle_columns() == columns


def test_rebuild_is_idempotent(history):
    rebuild()
    once = (_timeline(), _lifecycle_columns())
    rebuild()
    assert (_timeline(), _lifecycle_columns()) == once


def test_rebuild_never_touches_the_event_store(history):
    before = list(EventRecord.objects.values_list("id", "stream_id", "version", "payload"))
    rebuild()
    assert list(EventRecord.objects.values_list("id", "stream_id", "version", "payload")) == before


def test_a_deleted_draft_keeps_its_history(company, draft):
    _run(company, draft, ClosePayroll, ReopenPayroll)
    PayrollService(company=company).delete_payroll(draft.id)

    result = rebuild()

    assert result.statuses_projected == 0
    assert PayrollTimelineEntry.objects.filter(payroll_id=draft.id).count() == 3


def test_the_management_command_reports_what_it_replayed(history, capsys):
    call_command("rebuild_projections")
    assert "Replayed 8 events from 3 streams; 3 payroll statuses projected." in capsys.readouterr().out
