"""
T-19: characterization of the role guards on the payroll endpoints.

Written **before** removing the inline `if request.user.role != ...` checks
that duplicate `permission_classes`. For every write endpoint guarded by
`IsCustomerAdminOrReadOnly`, the permission class already rejects any role but
CUSTOMER_ADMIN before the handler runs, so the inline check (and the specific
message key it raises) is unreachable. These tests pin the response a
non-admin really gets, so the cleanup provably changes nothing.

The two GET endpoints (monthly report, dashboard) are different: a GET passes
`IsCustomerAdminOrReadOnly`/`IsAuthenticated` for any role, so their inline
check is the real guard and must stay - pinned below as well.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.infrastructure.models import Provider
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db

NON_ADMIN_ROLES = [UserRole.PROVIDER, UserRole.SUPER_ADMIN]


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    SubscriptionFactory(company=company)
    return company


@pytest.fixture
def payroll(company):
    provider = ProviderFactory(company=company, monthly_value=Decimal("4000.00"))
    return PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id, reference_month="01/2025"
    )


def _client_for(company, role):
    user = UserFactory(company=company, role=role)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _write_requests(payroll):
    pk = payroll.pk
    return [
        (
            reverse("payroll-calculate"),
            {"provider_id": payroll.provider_id, "reference_month": "02/2025"},
        ),
        (reverse("payroll-close", args=[pk]), {}),
        (reverse("payroll-mark-paid", args=[pk]), {}),
        (reverse("payroll-reopen", args=[pk]), {}),
        (reverse("payroll-transition", args=[pk]), {"action": "close"}),
        (
            reverse("payroll-email-report"),
            {"reference_month": "01/2025", "email": "x@example.com"},
        ),
    ]


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_write_endpoints_reject_non_admins_with_the_generic_permission_error(
    company, payroll, role
):
    client = _client_for(company, role)

    for url, body in _write_requests(payroll):
        res = client.post(url, body, format="json")
        assert res.status_code == 403, url
        assert res.json()["error"]["code"] == "permission_denied", url
        # The permission class answers first, with DRF's generic detail; the
        # per-endpoint "*_admin_only" keys were never reachable.
        assert "admin_only" not in res.json()["error"]["message"], url


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_write_endpoints_change_nothing_for_non_admins(company, payroll, role):
    client = _client_for(company, role)
    for url, body in _write_requests(payroll):
        client.post(url, body, format="json")

    payroll.refresh_from_db()
    assert payroll.status == "DRAFT"
    assert payroll.provider.payrolls.count() == 1


def test_super_admin_cannot_create_a_provider(company):
    # The old `else: serializer.save()` branch of perform_create was meant for
    # SUPER_ADMIN, but the permission class rejects that role on POST first.
    client = _client_for(company, UserRole.SUPER_ADMIN)
    before = Provider.objects.count()

    res = client.post(
        reverse("provider-list-create"),
        {"name": "X", "role": "Dev", "monthly_value": "1000.00"},
        format="json",
    )

    assert res.status_code == 403
    assert Provider.objects.count() == before


def test_customer_admin_still_creates_providers_in_their_own_company(company):
    client = _client_for(company, UserRole.CUSTOMER_ADMIN)

    res = client.post(
        reverse("provider-list-create"),
        {
            "name": "New Provider",
            "role": "Dev",
            "monthly_value": "1000.00",
            "document": "12345678000199",
            "email": "new@example.com",
            "payment_method": "PIX",
        },
        format="json",
    )

    assert res.status_code == 201, res.json()
    assert Provider.objects.get(pk=res.json()["id"]).company == company


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_get_monthly_report_keeps_its_inline_guard(company, role):
    client = _client_for(company, role)

    res = client.get(reverse("payroll-monthly-report"), {"reference_month": "01/2025"})

    assert res.status_code == 403
    assert res.json()["error"]["message"] == ErrorMessages.CUSTOMER_ADMIN_ONLY


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_get_dashboard_keeps_its_inline_guard(company, role):
    client = _client_for(company, role)

    res = client.get(reverse("dashboard"))

    assert res.status_code == 403
    assert res.json()["error"]["message"] == ErrorMessages.DASHBOARD_ADMIN_ONLY
