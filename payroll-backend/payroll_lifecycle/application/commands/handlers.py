"""
The write side: carries out lifecycle commands for ONE company (ADR 0018).

    load stream -> rebuild the aggregate -> decide -> append (expected version)
                -> project, all in one transaction

The handler returns only the stream's new version, never an entity: what the
client sees afterwards is a query (CQRS).
"""

from django.db import transaction
from django.utils import timezone

from payroll_lifecycle.application.projections import projector
from payroll_lifecycle.domain.aggregate import PayrollLifecycle
from payroll_lifecycle.domain.commands import (
    ClosePayroll,
    LifecycleCommand,
    MarkPayrollPaid,
    ReopenPayroll,
)
from payroll_lifecycle.domain.events import Event, LifecycleImported
from payroll_lifecycle.infrastructure import event_store
from site_manage.domain.exceptions import PayrollNotFoundError
from site_manage.integration import get_payroll_lifecycle_snapshot


class LifecycleCommandHandler:
    """
    Args:
        company_id: the tenant. Required: every lookup is scoped to it.
    """

    def __init__(self, *, company_id: int | None):
        if company_id is None:
            raise TypeError("LifecycleCommandHandler needs the company it acts for")
        self.company_id = company_id

    @transaction.atomic
    def handle(self, command: LifecycleCommand) -> int:
        """
        Returns:
            The stream's version after the command.

        Raises:
            PayrollNotFoundError: no such payroll in the company (404).
            PayrollTransitionError: not allowed from the current status (409).
            ConcurrencyConflictError: another command won the race (409).
        """
        snapshot = get_payroll_lifecycle_snapshot(
            company_id=self.company_id, payroll_id=command.payroll_id
        )
        if snapshot is None:
            raise PayrollNotFoundError(f"payroll {command.payroll_id}")

        stream_id = event_store.stream_id_for(command.payroll_id)
        stored = event_store.load_stream(stream_id)
        loaded = PayrollLifecycle.from_events(command.payroll_id, [r.event for r in stored])

        pending: list[Event] = []
        current = loaded
        if not loaded.started:
            # A payroll from before the event store: its stream starts from
            # the row as it is now, and that is visible in the history.
            bootstrap = LifecycleImported(
                status=snapshot["status"],
                closed_at=snapshot["closed_at"],
                paid_at=snapshot["paid_at"],
            )
            pending.append(bootstrap)
            current = loaded.apply(bootstrap)

        pending += current.decide(command)

        appended = event_store.append(
            stream_id=stream_id,
            company_id=self.company_id,
            actor_id=command.actor_id,
            events=pending,
            expected_version=loaded.version,
            occurred_at=command.at,
        )
        projector.project(loaded, appended)
        return appended[-1].version


# The public action names (the `transition/` body and the legacy routes).
_COMMANDS: dict[str, type[ClosePayroll] | type[MarkPayrollPaid] | type[ReopenPayroll]] = {
    "close": ClosePayroll,
    "mark-paid": MarkPayrollPaid,
    "reopen": ReopenPayroll,
}

ACTIONS = tuple(_COMMANDS)


def command_for(action: str, *, payroll_id: int, actor_id: int | None) -> LifecycleCommand | None:
    """The command for a public action name, stamped now; None if unknown."""
    command_type = _COMMANDS.get(action)
    if command_type is None:
        return None
    return command_type(payroll_id=payroll_id, actor_id=actor_id, at=timezone.now())
