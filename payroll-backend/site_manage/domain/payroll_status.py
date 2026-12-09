"""
The payroll lifecycle as an explicit state machine.

    DRAFT --close--> CLOSED --mark_paid--> PAID
      ^                |
      +-----reopen-----+

PAID is final. Only a DRAFT can be recalculated or deleted. Before this module
the rules were `if status != ...` checks repeated in every command.

The status values match `site_manage.infrastructure.models.PayrollStatus`
(a test locks that); they are repeated here so the domain imports no models.
"""

from site_manage.domain.exceptions import (
    PayrollNotDeletableError,
    PayrollNotEditableError,
    PayrollTransitionError,
)

DRAFT = "DRAFT"
CLOSED = "CLOSED"
PAID = "PAID"

# action -> (allowed source status, target status)
TRANSITIONS: dict[str, tuple[str, str]] = {
    "close": (DRAFT, CLOSED),
    "mark_paid": (CLOSED, PAID),
    "reopen": (CLOSED, DRAFT),
}


def next_status(current: str, action: str) -> str:
    """
    The status `action` leads to from `current`.

    Raises:
        PayrollTransitionError: when the action is not allowed from `current`.
        KeyError: for an unknown action (a programming error).
    """
    source, target = TRANSITIONS[action]
    if current != source:
        raise PayrollTransitionError(f"cannot {action} a payroll in status {current}")
    return target


def ensure_editable(current: str) -> None:
    if current != DRAFT:
        raise PayrollNotEditableError(f"cannot edit a payroll in status {current}")


def ensure_deletable(current: str) -> None:
    if current != DRAFT:
        raise PayrollNotDeletableError(f"cannot delete a payroll in status {current}")
