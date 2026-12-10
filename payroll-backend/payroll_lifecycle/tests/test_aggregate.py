"""
The aggregate is pure: given events, when a command, then events or a refusal.
No database.
"""

from datetime import datetime, timezone

import pytest

from payroll_lifecycle.domain.aggregate import PayrollLifecycle
from payroll_lifecycle.domain.commands import ClosePayroll, MarkPayrollPaid, ReopenPayroll
from payroll_lifecycle.domain.events import (
    LifecycleImported,
    PayrollClosed,
    PayrollMarkedPaid,
    PayrollReopened,
)
from payroll_lifecycle.domain.exceptions import LifecycleNotStartedError
from payroll_lifecycle.infrastructure.serialization import from_record, to_record
from site_manage.domain.exceptions import PayrollTransitionError

T0 = datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 2, 1, 9, 0, tzinfo=timezone.utc)
T2 = datetime(2026, 2, 5, 15, 30, tzinfo=timezone.utc)

DRAFT_IMPORTED = LifecycleImported(status="DRAFT", closed_at=None, paid_at=None)


def _state(*events):
    return PayrollLifecycle.from_events(7, events)


def test_an_empty_stream_has_no_state():
    state = _state()
    assert state.status is None
    assert state.version == 0
    assert not state.started


def test_the_state_is_the_fold_of_the_events():
    state = _state(
        DRAFT_IMPORTED,
        PayrollClosed(closed_at=T0),
        PayrollReopened(reopened_at=T1),
        PayrollClosed(closed_at=T1),
        PayrollMarkedPaid(paid_at=T2),
    )
    assert (state.status, state.closed_at, state.paid_at, state.version) == (
        "PAID",
        T1,
        T2,
        5,
    )


def test_reopening_clears_the_closing_time():
    state = _state(DRAFT_IMPORTED, PayrollClosed(closed_at=T0), PayrollReopened(reopened_at=T1))
    assert state.status == "DRAFT"
    assert state.closed_at is None


@pytest.mark.parametrize(
    "history, command, expected",
    [
        ([DRAFT_IMPORTED], ClosePayroll(7, 1, T1), [PayrollClosed(closed_at=T1)]),
        (
            [DRAFT_IMPORTED, PayrollClosed(closed_at=T0)],
            MarkPayrollPaid(7, 1, T1),
            [PayrollMarkedPaid(paid_at=T1)],
        ),
        (
            [DRAFT_IMPORTED, PayrollClosed(closed_at=T0)],
            ReopenPayroll(7, 1, T1),
            [PayrollReopened(reopened_at=T1)],
        ),
    ],
)
def test_allowed_commands_produce_their_event(history, command, expected):
    assert _state(*history).decide(command) == expected


@pytest.mark.parametrize(
    "history, command",
    [
        ([DRAFT_IMPORTED], MarkPayrollPaid(7, 1, T1)),  # skips closing
        ([DRAFT_IMPORTED], ReopenPayroll(7, 1, T1)),  # already a draft
        ([DRAFT_IMPORTED, PayrollClosed(closed_at=T0)], ClosePayroll(7, 1, T1)),
        (
            [DRAFT_IMPORTED, PayrollClosed(closed_at=T0), PayrollMarkedPaid(paid_at=T1)],
            ReopenPayroll(7, 1, T2),  # paid is final
        ),
    ],
)
def test_illegal_commands_are_refused_by_the_shared_state_machine(history, command):
    with pytest.raises(PayrollTransitionError):
        _state(*history).decide(command)


def test_deciding_on_an_empty_stream_is_a_programming_error():
    with pytest.raises(LifecycleNotStartedError):
        _state().decide(ClosePayroll(7, 1, T1))


def test_decide_does_not_change_the_state():
    state = _state(DRAFT_IMPORTED)
    state.decide(ClosePayroll(7, 1, T1))
    assert state.status == "DRAFT"
    assert state.version == 1


@pytest.mark.parametrize(
    "event",
    [
        LifecycleImported(status="CLOSED", closed_at=T0, paid_at=None),
        DRAFT_IMPORTED,
        PayrollClosed(closed_at=T0),
        PayrollMarkedPaid(paid_at=T1),
        PayrollReopened(reopened_at=T2),
    ],
    ids=lambda e: type(e).__name__,
)
def test_every_event_survives_storage(event):
    assert from_record(*to_record(event)) == event


def test_an_unknown_schema_version_is_not_guessed():
    event_type, _, payload = to_record(PayrollClosed(closed_at=T0))
    with pytest.raises(ValueError, match="no upcaster"):
        from_record(event_type, 99, payload)
