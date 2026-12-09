from site_manage.infrastructure.models import PayrollConfiguration, Provider


def create_default_payroll_config(*, company_id: int) -> None:
    """
    Integration helper for other apps (e.g. `users`) to call, so that the
    default payroll configuration exists once a company is registered or
    approved.
    """
    PayrollConfiguration.objects.get_or_create(company_id=company_id)


def get_provider_count_for_company(*, company_id: int) -> int:
    return Provider.objects.filter(company_id=company_id).count()


def get_total_providers_for_super_admin() -> int:
    return Provider.objects.count()
