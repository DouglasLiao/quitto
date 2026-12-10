"""
The payroll lifecycle aggregate (ADR 0018).

Its state is never loaded from a row: it is the fold of the stream's events.

    from_events(payroll_id, events)  -> the state after every event
    apply(event)                     -> the next state; never fails (a fact happened)
    decide(command)                  -> the new events, or a refusal

Which transitions are legal is not redefined here: `decide` asks
`site_manage.domain.payroll_status`, the single definition of the state
machine.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime

from payroll_lifecycle.domain.commands import (
    ClosePayroll,
    LifecycleCommand,
    MarkPayrollPaid,
    ReopenPayroll,
)
from payroll_lifecycle.domain.events import (
    Event,
    LifecycleImported,
    PayrollClosed,
    PayrollMarkedPaid,
    PayrollReopened,
)
from payroll_lifecycle.domain.exceptions import LifecycleNotStartedError
import site_manage.domain.payroll_status as payroll_status


@dataclass(frozen=True)
class PayrollLifecycle:
    payroll_id: int
    status: str | None = None  # None: the stream is empty
    closed_at: datetime | None = None
    paid_at: datetime | None = None
    version: int = 0  # how many events have been applied

    @classmethod
    def from_events(cls, payroll_id: int, events: Iterable[Event]) -> "PayrollLifecycle":
        state = cls(payroll_id=payroll_id)
        for event in events:
            state = state.apply(event)
        return state

    @property
    def started(self) -> bool:
        return self.version > 0

    def apply(self, event: Event) -> "PayrollLifecycle":
        next_version = self.version + 1
        match event:
            case LifecycleImported(status=status, closed_at=closed_at, paid_at=paid_at):
                return replace(
                    self,
                    status=status,
                    closed_at=closed_at,
                    paid_at=paid_at,
                    version=next_version,
                )
            case PayrollClosed(closed_at=closed_at):
                return replace(
                    self,
                    status=payroll_status.CLOSED,
                    closed_at=closed_at,
                    version=next_version,
                )
            case PayrollMarkedPaid(paid_at=paid_at):
                return replace(
                    self, status=payroll_status.PAID, paid_at=paid_at, version=next_version
                )
            case PayrollReopened():
                # Same columns as the pre-event-store transition: reopening
                # clears the closing time.
                return replace(
                    self, status=payroll_status.DRAFT, closed_at=None, version=next_version
                )
        raise TypeError(f"unknown event {event!r}")

    def decide(self, command: LifecycleCommand) -> list[Event]:
        """
        The events that carrying out `command` produces.

        Raises:
            PayrollTransitionError: the transition is not allowed from the
                current status (409).
            LifecycleNotStartedError: the stream is empty (a handler bug).
        """
        if self.status is None:
            raise LifecycleNotStartedError(f"payroll {self.payroll_id} has no stream")
        match command:
            case ClosePayroll(at=at):
                payroll_status.next_status(self.status, "close")
                return [PayrollClosed(closed_at=at)]
            case MarkPayrollPaid(at=at):
                payroll_status.next_status(self.status, "mark_paid")
                return [PayrollMarkedPaid(paid_at=at)]
            case ReopenPayroll(at=at):
                payroll_status.next_status(self.status, "reopen")
                return [PayrollReopened(reopened_at=at)]
        raise TypeError(f"unknown command {command!r}")
