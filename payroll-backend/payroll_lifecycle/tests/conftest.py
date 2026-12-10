import pytest
from rest_framework.test import APIClient

from site_manage.application.commands.payroll_service import PayrollService
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    UserFactory,
)
from users.models import UserRole


def _company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def company():
    return _company()


@pytest.fixture
def other_company():
    return _company()


@pytest.fixture
def admin(company):
    return UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)


@pytest.fixture
def admin_client(admin):
    client = APIClient()
    client.force_authenticate(admin)
    return client


@pytest.fixture
def make_draft():
    def make(company, reference_month="01/2026"):
        return PayrollService(company=company).create_payroll(
            provider_id=ProviderFactory(company=company).id,
            reference_month=reference_month,
        )

    return make


@pytest.fixture
def draft(company, make_draft):
    return make_draft(company)
