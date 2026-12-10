"""
Status projection: the aggregate's state onto `Payroll.status`,
`closed_at` and `paid_at` (ADR 0018).

Always synchronous, in the command's transaction. The rest of the system
(edit/delete guards, listings, reports) reads these columns; if they lagged,
a payroll could be edited after it was closed.
"""

from payroll_lifecycle.domain.aggregate import PayrollLifecycle
from site_manage.integration import (
    apply_payroll_lifecycle_status,
    get_payroll_lifecycle_snapshot,
)


def project(*, company_id: int, state: PayrollLifecycle) -> bool:
    """
    Write the state onto the payroll row. Returns False, writing nothing,
    when the payroll no longer exists (a deleted draft keeps its stream).
    """
    if state.status is None:
        return False
    if get_payroll_lifecycle_snapshot(company_id=company_id, payroll_id=state.payroll_id) is None:
        return False
    apply_payroll_lifecycle_status(
        company_id=company_id,
        payroll_id=state.payroll_id,
        status=state.status,
        closed_at=state.closed_at,
        paid_at=state.paid_at,
    )
    return True
