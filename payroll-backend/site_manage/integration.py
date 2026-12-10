"""
site_manage/integration.py - the `site_manage` app's public interface for
other apps.

Callers: the API layer of `users` (ADR 0009: the inner layers of `users`
never import `site_manage`) and the `payroll_lifecycle` study app (ADR 0018),
which reads and projects payroll status only through the lifecycle helpers
below. It owns no logic of its own: each helper
delegates to a command (writes) or a selector (reads), so the rules live in one
place whichever app asks.
"""

from datetime import datetime
from typing import TypedDict

from rest_framework.utils.serializer_helpers import ReturnDict

from site_manage.api.serializers import PayrollDetailSerializer, ProviderSerializer
from site_manage.application.commands.payroll_config_service import (
    PayrollConfigService,
)
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.application.queries.selectors import (
    payroll_get_for_company,
    provider_count_for_company,
    provider_count_total,
    provider_list_for_company,
)
from users.application.queries.selectors import company_get_by_id

# The provider representation, for callers that document it (OpenAPI).
ProviderRepresentation = ProviderSerializer
# The payroll representation the transition endpoints answer with.
PayrollDetailRepresentation = PayrollDetailSerializer


class PayrollLifecycleSnapshot(TypedDict):
    """The lifecycle columns of one payroll, as stored today."""

    payroll_id: int
    status: str
    closed_at: datetime | None
    paid_at: datetime | None


def create_default_payroll_config(*, company_id: int) -> None:
    """
    Make sure the company has a payroll configuration (with the defaults).

    `users` receives this function by injection when it registers or approves
    a company - see `CompanyManager.register_company`.
    """
    PayrollConfigService.ensure_default_config(company_id=company_id)


def get_provider_count_for_company(*, company_id: int) -> int:
    return provider_count_for_company(company_id=company_id)


def get_total_providers_for_super_admin() -> int:
    return provider_count_total()


def get_company_providers(*, company_id: int) -> list[dict]:
    """Every provider of a company, in the public provider representation."""
    return ProviderSerializer(
        provider_list_for_company(company_id=company_id), many=True
    ).data


# ── Payroll lifecycle (ADR 0018) ──────────────────────────────────────────


def get_payroll_lifecycle_snapshot(
    *, company_id: int, payroll_id: int
) -> PayrollLifecycleSnapshot | None:
    """The payroll's current lifecycle columns, or None outside the company."""
    payroll = payroll_get_for_company(company_id=company_id, payroll_id=payroll_id)
    if payroll is None:
        return None
    return PayrollLifecycleSnapshot(
        payroll_id=payroll.id,
        status=payroll.status,
        closed_at=payroll.closed_at,
        paid_at=payroll.paid_at,
    )


def apply_payroll_lifecycle_status(
    *,
    company_id: int,
    payroll_id: int,
    status: str,
    closed_at: datetime | None,
    paid_at: datetime | None,
) -> None:
    """Project the lifecycle state onto the payroll row (scoped, row-locked)."""
    service = PayrollService(company=company_get_by_id(company_id=company_id))
    service.apply_lifecycle_projection(
        payroll_id, status=status, closed_at=closed_at, paid_at=paid_at
    )


def get_payroll_detail(*, company_id: int, payroll_id: int) -> ReturnDict | None:
    """The payroll in the detail representation, or None outside the company."""
    payroll = payroll_get_for_company(company_id=company_id, payroll_id=payroll_id)
    if payroll is None:
        return None
    return PayrollDetailSerializer(payroll).data
