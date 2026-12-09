"""
site_manage/integration.py - the `site_manage` app's public interface for
other apps.

Only the API layer of `users` may call it (ADR 0009: the inner layers of
`users` never import `site_manage`). It owns no logic of its own: each helper
delegates to a command (writes) or a selector (reads), so the rules live in one
place whichever app asks.
"""

from site_manage.api.serializers import ProviderSerializer
from site_manage.application.commands.payroll_config_service import (
    PayrollConfigService,
)
from site_manage.application.queries.selectors import (
    provider_count_for_company,
    provider_count_total,
    provider_list_for_company,
)

# The provider representation, for callers that document it (OpenAPI).
ProviderRepresentation = ProviderSerializer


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
