"""
Task T-07 tests: reading does not write.

The bug measured in the audit: `selectors.math_template_list()` — a *selector*,
that is, a pure read by contract — called `PayrollMathTemplate.objects
.create(...)` when it did not find the default template. A single `GET
/users/math-templates/` inserted a row in the database (measured: 0 → 1). The
same `create` was duplicated in
`payroll_service._calculate_payroll_values`.

The template's existence is now the responsibility of the data migration
`0006_default_payroll_math_template` (and of `populate_db`), and both call
sites only read.

A note on the test environment: the migrations run against the test database,
so the default template **already exists** throughout this suite — exactly as
it now does in production. Where a test needs the "no template" scenario, it
deletes it explicitly.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from site_manage.application.commands.payroll_service import PayrollService
from site_manage.application.queries.selectors import (
    math_template_get_default,
    math_template_list,
)
from site_manage.infrastructure.models import PayrollMathTemplate
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db


@pytest.fixture
def super_admin_client():
    user = UserFactory(role=UserRole.SUPER_ADMIN, company=None, is_staff=True)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# ==============================================================================
# The migration guarantees the template
# ==============================================================================


def test_the_migration_left_the_default_template_ready():
    template = math_template_get_default()

    assert template is not None
    assert template.name == "Default"
    assert template.is_default is True
    assert template.overtime_percentage == Decimal("50.00")
    assert template.night_shift_percentage == Decimal("20.00")
    assert template.holiday_percentage == Decimal("100.00")
    assert template.advance_percentage == Decimal("40.00")


def test_there_is_exactly_one_default_template():
    assert PayrollMathTemplate.objects.filter(is_default=True).count() == 1


# ==============================================================================
# math_template_list is a pure read
# ==============================================================================


def test_math_template_list_creates_nothing_when_the_template_is_present():
    before = PayrollMathTemplate.objects.count()

    list(math_template_list())

    assert PayrollMathTemplate.objects.count() == before


def test_math_template_list_creates_nothing_even_with_an_empty_table():
    """The case that used to insert a row: empty table + a read."""
    PayrollMathTemplate.objects.all().delete()
    assert PayrollMathTemplate.objects.count() == 0

    result = list(math_template_list())

    assert result == []
    assert PayrollMathTemplate.objects.count() == 0


def test_math_template_list_is_ordered_by_name():
    PayrollMathTemplate.objects.create(name="Zeta")
    PayrollMathTemplate.objects.create(name="Alpha")

    names = [t.name for t in math_template_list()]

    assert names == sorted(names)


def test_math_template_list_called_many_times_accumulates_no_rows():
    """Proof against the race condition: N reads, zero writes."""
    PayrollMathTemplate.objects.all().delete()

    for _ in range(10):
        list(math_template_list())

    assert PayrollMathTemplate.objects.count() == 0


# ==============================================================================
# The HTTP endpoint does not write
# ==============================================================================


def test_get_math_templates_does_not_change_the_database(super_admin_client):
    before = PayrollMathTemplate.objects.count()

    response = super_admin_client.get(reverse("math-template-list-create"))

    assert response.status_code == 200
    assert PayrollMathTemplate.objects.count() == before


def test_get_math_templates_with_an_empty_table_returns_an_empty_list(
    super_admin_client,
):
    PayrollMathTemplate.objects.all().delete()

    response = super_admin_client.get(reverse("math-template-list-create"))

    assert response.status_code == 200
    data_in = response.data["results"] if "results" in response.data else response.data
    assert data_in == []
    assert PayrollMathTemplate.objects.count() == 0


def test_ten_consecutive_gets_create_no_row_at_all(super_admin_client):
    PayrollMathTemplate.objects.all().delete()
    url = reverse("math-template-list-create")

    for _ in range(10):
        super_admin_client.get(url)

    assert PayrollMathTemplate.objects.count() == 0


# ==============================================================================
# The payroll calculation does not write configuration
# ==============================================================================


def test_calculating_a_payroll_without_a_company_config_creates_no_template():
    """
    A company with no `PayrollConfiguration` falls back to the default
    template. Before T-07 this path created the template; now it only reads.
    """
    company = CompanyFactory()  # deliberately without a PayrollConfiguration
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))
    before = PayrollMathTemplate.objects.count()

    PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    assert PayrollMathTemplate.objects.count() == before


def test_the_calculation_uses_the_default_templates_percentages():
    """hourly_rate = 5000/220 = 22,73; 10h × (22,73 × 1,5) = 340,95."""
    company = CompanyFactory()
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))

    payroll = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    assert payroll.overtime_amount == Decimal("340.95")


def test_the_calculation_falls_back_to_the_domain_constants():
    """
    A hand-manipulated database with no template at all: the calculation does
    not break and does not write — it uses the `DEFAULT_*_MULTIPLIER`
    constants, which are numerically equal to the default template. The result
    is therefore identical.
    """
    PayrollMathTemplate.objects.all().delete()
    company = CompanyFactory()
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))

    payroll = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
        holiday_hours=Decimal("8"),
        night_hours=Decimal("5"),
    )

    assert PayrollMathTemplate.objects.count() == 0
    assert payroll.overtime_amount == Decimal("340.95")  # × 1,5
    assert payroll.holiday_amount == Decimal("363.68")  # × 2,0
    assert payroll.night_shift_amount == Decimal("136.38")  # × 1,2


def test_the_company_config_takes_precedence_over_the_default_template():
    company = CompanyFactory()
    PayrollConfigurationFactory(
        company=company, overtime_percentage=Decimal("100.00")
    )
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))

    payroll = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    assert payroll.overtime_amount == Decimal("454.60")  # × 2,0


def test_several_consecutive_calculations_accumulate_no_templates():
    PayrollMathTemplate.objects.all().delete()
    company = CompanyFactory()
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))
    service = PayrollService(company=provider.company)

    for month in ["01/2026", "02/2026", "03/2026"]:
        service.create_payroll(provider_id=provider.id, reference_month=month)

    assert PayrollMathTemplate.objects.count() == 0
