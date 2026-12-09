"""
Characterization of the `site_manage` rules that move out of the API layer.

These tests were written **before** the change and pass against the old code,
where the rules lived inside the views. They pin the HTTP contract (statuses,
error keys, bodies) so that moving the rules into `application/commands`,
`application/queries` and `domain` stays invisible from outside.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.infrastructure.models import (
    Payroll,
    PayrollConfiguration,
    PayrollMathTemplate,
    Provider,
)
from site_manage.integration import (
    create_default_payroll_config,
    get_provider_count_for_company,
    get_total_providers_for_super_admin,
)
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db


def _client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def admin_client(company):
    return _client(UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN))


@pytest.fixture
def super_client():
    return _client(UserFactory(company=None, role=UserRole.SUPER_ADMIN))


def _error(res):
    return res.json()["error"]


# ── POST /providers/bulk-vt-fare/ ────────────────────────────────────────────


def test_bulk_vt_fare_updates_only_vt_enabled_providers_of_the_tenant(
    company, admin_client
):
    on = ProviderFactory(company=company, vt_enabled=True, vt_fare=Decimal("4.00"))
    off = ProviderFactory(company=company, vt_enabled=False, vt_fare=Decimal("4.00"))
    foreign = ProviderFactory(
        company=CompanyFactory(), vt_enabled=True, vt_fare=Decimal("4.00")
    )

    res = admin_client.post(
        reverse("provider-bulk-vt-fare"), {"vt_fare": "5.25"}, format="json"
    )

    assert res.status_code == 200
    assert res.json() == {"updated": 1, "vt_fare": "5.25"}
    on.refresh_from_db()
    off.refresh_from_db()
    foreign.refresh_from_db()
    assert on.vt_fare == Decimal("5.25")
    assert off.vt_fare == Decimal("4.00")
    assert foreign.vt_fare == Decimal("4.00")


def test_bulk_vt_fare_accepts_a_json_number(company, admin_client):
    ProviderFactory(company=company, vt_enabled=True)

    res = admin_client.post(
        reverse("provider-bulk-vt-fare"), {"vt_fare": 6}, format="json"
    )

    assert res.status_code == 200
    assert res.json() == {"updated": 1, "vt_fare": "6"}


@pytest.mark.parametrize(
    "payload, message",
    [
        ({}, ErrorMessages.VALIDATION_REQUIRED),
        ({"vt_fare": ""}, ErrorMessages.VALIDATION_REQUIRED),
        ({"vt_fare": "   "}, ErrorMessages.VALIDATION_REQUIRED),
        ({"vt_fare": "abc"}, ErrorMessages.VALIDATION_INVALID_VALUE),
        ({"vt_fare": "-1"}, ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ({"vt_fare": "1000"}, ErrorMessages.PROVIDER_VT_FARE_LIMIT_EXCEEDED),
    ],
)
def test_bulk_vt_fare_validation(admin_client, payload, message):
    res = admin_client.post(reverse("provider-bulk-vt-fare"), payload, format="json")

    assert res.status_code == 400
    assert _error(res)["field_errors"] == {"vt_fare": [message]}


# ── POST /providers/ (plan limit) ────────────────────────────────────────────


def _provider_payload(**extra):
    return {
        "name": "New Provider",
        "role": "Dev",
        "monthly_value": "3000.00",
        "monthly_hours": 220,
        **extra,
    }


def test_create_provider_joins_the_admins_company(company, admin_client):
    SubscriptionFactory(company=company, max_providers=5)

    res = admin_client.post(
        reverse("provider-list-create"), _provider_payload(), format="json"
    )

    assert res.status_code == 201, res.json()
    provider = Provider.objects.get(pk=res.json()["id"])
    assert provider.company_id == company.id
    assert res.json()["name"] == "New Provider"


def test_create_provider_over_the_plan_limit_is_400(company, admin_client):
    SubscriptionFactory(company=company, max_providers=1)
    ProviderFactory(company=company)

    res = admin_client.post(
        reverse("provider-list-create"), _provider_payload(), format="json"
    )

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.PROVIDER_LIMIT_REACHED
    assert Provider.objects.filter(company=company).count() == 1


def test_create_provider_without_subscription_is_400(admin_client):
    res = admin_client.post(
        reverse("provider-list-create"), _provider_payload(), format="json"
    )

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.PROVIDER_LIMIT_REACHED


# ── GET /providers/ (filters) ────────────────────────────────────────────────


def _names(res):
    return [row["name"] for row in res.json()["results"]]


def test_provider_list_filters(company, admin_client):
    ProviderFactory(company=company, name="Bruno", role="Designer", payment_method="PIX")
    ProviderFactory(company=company, name="Ana", role="Dev", payment_method="TED")
    ProviderFactory(company=company, name="Carla", role="Dev Ops", payment_method="PIX")
    ProviderFactory(company=CompanyFactory(), name="Alien", role="Dev")
    url = reverse("provider-list-create")

    assert _names(admin_client.get(url)) == ["Ana", "Bruno", "Carla"]
    assert _names(admin_client.get(url, {"role": "Dev"})) == ["Ana"]
    assert _names(admin_client.get(url, {"payment_method": "PIX"})) == ["Bruno", "Carla"]
    assert _names(admin_client.get(url, {"search": "dev"})) == ["Ana", "Carla"]
    assert _names(admin_client.get(url, {"search": "bru"})) == ["Bruno"]


# ── GET /payrolls/ (filters) ─────────────────────────────────────────────────


def test_payroll_list_filters_and_ordering(company, admin_client):
    ana = ProviderFactory(company=company, name="Ana")
    bia = ProviderFactory(company=company, name="Bia")
    service = PayrollService(company=company)
    p1 = service.create_payroll(provider_id=bia.id, reference_month="12/2025")
    p2 = service.create_payroll(provider_id=ana.id, reference_month="02/2026")
    p3 = service.create_payroll(provider_id=bia.id, reference_month="02/2026")
    service.close_payroll(p3.id)
    url = reverse("payroll-list")

    def ids(params=None):
        return [row["id"] for row in admin_client.get(url, params or {}).json()["results"]]

    assert ids() == [p2.id, p3.id, p1.id]
    assert ids({"status": "CLOSED"}) == [p3.id]
    assert ids({"reference_month": "12/2025"}) == [p1.id]
    assert ids({"provider": bia.id}) == [p3.id, p1.id]


# ── DELETE /payrolls/<pk>/ ───────────────────────────────────────────────────


def test_delete_draft_payroll_is_204(company, admin_client):
    payroll = PayrollService(company=company).create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )

    res = admin_client.delete(reverse("payroll-detail", args=[payroll.id]))

    assert res.status_code == 204
    assert not Payroll.objects.filter(pk=payroll.id).exists()


def test_delete_closed_payroll_is_409(company, admin_client):
    service = PayrollService(company=company)
    payroll = service.create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )
    service.close_payroll(payroll.id)

    res = admin_client.delete(reverse("payroll-detail", args=[payroll.id]))

    assert res.status_code == 409
    assert _error(res)["code"] == "conflict"
    assert _error(res)["message"] == ErrorMessages.PAYROLL_DELETE_ONLY_DRAFT
    assert Payroll.objects.filter(pk=payroll.id).exists()


def test_delete_payroll_of_another_company_is_404(admin_client):
    foreign = ProviderFactory(company=CompanyFactory())
    payroll = PayrollService(company=foreign.company).create_payroll(
        provider_id=foreign.id,
        reference_month="01/2026",
    )

    res = admin_client.delete(reverse("payroll-detail", args=[payroll.id]))

    assert res.status_code == 404
    assert Payroll.objects.filter(pk=payroll.id).exists()


def test_update_payroll_returns_the_recalculated_detail(company, admin_client):
    payroll = PayrollService(company=company).create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )

    res = admin_client.patch(
        reverse("payroll-detail", args=[payroll.id]),
        {"overtime_hours_50": "10"},
        format="json",
    )

    assert res.status_code == 200, res.json()
    assert res.json()["id"] == payroll.id
    assert Decimal(res.json()["overtime_hours_50"]) == Decimal("10")


# ── /users/math-templates/<pk>/ ──────────────────────────────────────────────


@pytest.fixture
def default_template():
    return PayrollMathTemplate.objects.create(name="System Default", is_default=True)


@pytest.fixture
def custom_template():
    return PayrollMathTemplate.objects.create(name="Custom")


def test_default_template_cannot_be_updated(super_client, default_template):
    res = super_client.patch(
        reverse("math-template-detail", args=[default_template.id]),
        {"description": "changed"},
        format="json",
    )

    assert res.status_code == 403
    assert _error(res)["message"] == ErrorMessages.TEMPLATE_DEFAULT_IMMUTABLE
    default_template.refresh_from_db()
    assert default_template.description == ""


def test_default_template_cannot_be_deleted(super_client, default_template):
    res = super_client.delete(
        reverse("math-template-detail", args=[default_template.id])
    )

    assert res.status_code == 403
    assert _error(res)["message"] == ErrorMessages.TEMPLATE_DEFAULT_UNDELETABLE
    assert PayrollMathTemplate.objects.filter(pk=default_template.id).exists()


def test_custom_template_can_be_updated_and_deleted(super_client, custom_template):
    url = reverse("math-template-detail", args=[custom_template.id])

    res = super_client.patch(url, {"description": "changed"}, format="json")
    assert res.status_code == 200
    assert res.json()["description"] == "changed"

    assert super_client.delete(url).status_code == 204
    assert not PayrollMathTemplate.objects.filter(pk=custom_template.id).exists()


# ── GET /dashboard/ (period parsing) ─────────────────────────────────────────


def test_dashboard_custom_range_selects_the_months_inside_it(company, admin_client):
    provider = ProviderFactory(company=company)
    service = PayrollService(company=company)
    for month in ("12/2025", "01/2026", "03/2026"):
        service.create_payroll(provider_id=provider.id, reference_month=month)

    res = admin_client.get(
        reverse("dashboard"), {"start_date": "2025-12-15", "end_date": "2026-01-02"}
    )

    assert res.status_code == 200
    assert sorted(res.json()["monthly_aggregation"]) == ["01/2026", "12/2025"]


def test_dashboard_invalid_date_is_400(admin_client):
    res = admin_client.get(
        reverse("dashboard"), {"start_date": "15/12/2025", "end_date": "2026-01-02"}
    )

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.INVALID_DATE_FORMAT


# ── site_manage.integration ──────────────────────────────────────────────────


def test_integration_helpers(company):
    fresh = CompanyFactory()
    create_default_payroll_config(company_id=fresh.id)
    create_default_payroll_config(company_id=fresh.id)
    assert PayrollConfiguration.objects.filter(company=fresh).count() == 1

    ProviderFactory.create_batch(2, company=company)
    ProviderFactory(company=fresh)
    assert get_provider_count_for_company(company_id=company.id) == 2
    assert get_total_providers_for_super_admin() == Provider.objects.count() == 3


def test_dashboard_period_all_has_no_month_filter(company, admin_client):
    provider = ProviderFactory(company=company)
    PayrollService(company=company).create_payroll(
        provider_id=provider.id, reference_month="01/2019"
    )

    res = admin_client.get(reverse("dashboard"), {"period": "all"})

    assert res.status_code == 200
    assert "01/2019" in res.json()["monthly_aggregation"]
