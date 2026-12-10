"""
payroll_lifecycle/integration.py - the study app's public interface (ADR 0018).

Nothing calls it today; it exists so that, if another app ever needs a
payroll's history, it asks here instead of reaching into the read models.
Delegates to the selectors, like every integration module (ADR 0016).
"""

from payroll_lifecycle.api.serializers import PayrollTimelineEntrySerializer
from payroll_lifecycle.application.queries.selectors import timeline_for_payroll


def get_payroll_timeline(*, company_id: int, payroll_id: int) -> list[dict[str, str | int | None]]:
    """The payroll's lifecycle history, oldest first, in the API representation."""
    return PayrollTimelineEntrySerializer(
        timeline_for_payroll(company_id=company_id, payroll_id=payroll_id), many=True
    ).data
