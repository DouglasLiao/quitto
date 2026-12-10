"""
The intents a client can express about a payroll's lifecycle (ADR 0018).

A command may be refused; an event is a fact. `at` is passed in by the handler
so the domain stays deterministic and testable without freezing time.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ClosePayroll:
    payroll_id: int
    actor_id: int | None
    at: datetime


@dataclass(frozen=True)
class MarkPayrollPaid:
    payroll_id: int
    actor_id: int | None
    at: datetime


@dataclass(frozen=True)
class ReopenPayroll:
    payroll_id: int
    actor_id: int | None
    at: datetime


LifecycleCommand = ClosePayroll | MarkPayrollPaid | ReopenPayroll
