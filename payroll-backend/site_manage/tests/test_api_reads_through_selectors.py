"""
B1: characterization of the endpoints whose reads move from the ORM (in the
API layer) to the selectors.

Written **before** the change and green against the old code. The point is
that routing reads through `application/queries/selectors.py` is invisible
from outside: same statuses, same 404/403 distinction, same bodies.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from site_manage.infrastructure.models import Payroll
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)
from users.models import Subscription, UserRole

pytestmark = pytest.mark.django_db

MISSING_PK = 999_999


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


# ── POST /payrolls/calculate/ ────────────────────────────────────────────────


def test_calculate_unknown_provider_is_404(admin_client):
    res = admin_client.post(
        reverse("payroll-calculate"),
        {"provider_id": MISSING_PK, "reference_month": "01/2025"},
        format="json",
    )

    assert res.status_code == 404
    assert res.json()["error"]["message"] == ErrorMessages.PROVIDER_NOT_FOUND


def test_calculate_provider_of_another_company_is_403_not_404(admin_client):
    # The distinction is part of the contract: the old code looked the
    # provider up globally and then compared companies.
    foreign = ProviderFactory(company=CompanyFactory())

    res = admin_client.post(
        reverse("payroll-calculate"),
        {"provider_id": foreign.id, "reference_month": "01/2025"},
        format="json",
    )

    assert res.status_code == 403
    assert (
        res.json()["error"]["message"]
        == ErrorMessages.PAYROLL_CREATE_PROVIDER_FORBIDDEN
    )
    assert not Payroll.objects.filter(provider=foreign).exists()


def test_calculate_own_provider_is_201(admin_client, company):
    provider = ProviderFactory(company=company, monthly_value=Decimal("4000.00"))

    res = admin_client.post(
        reverse("payroll-calculate"),
        {"provider_id": provider.id, "reference_month": "01/2025"},
        format="json",
    )

    assert res.status_code == 201
    assert res.json()["provider"]["id"] == provider.id


# ── /users/subscriptions/ ────────────────────────────────────────────────────


def test_subscription_detail_and_404(super_client):
    sub = SubscriptionFactory(company=CompanyFactory())

    ok = super_client.get(reverse("subscription-detail", args=[sub.pk]))
    missing = super_client.get(reverse("subscription-detail", args=[MISSING_PK]))

    assert ok.status_code == 200
    assert ok.json()["id"] == sub.pk
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_subscription_renew_and_404(super_client):
    sub = SubscriptionFactory(company=CompanyFactory(), is_active=False)

    ok = super_client.post(
        reverse("subscription-renew", args=[sub.pk]), {}, format="json"
    )
    missing = super_client.post(
        reverse("subscription-renew", args=[MISSING_PK]), {}, format="json"
    )

    assert ok.status_code == 200
    assert Subscription.objects.get(pk=sub.pk).is_active is True
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_subscription_delete(super_client):
    sub = SubscriptionFactory(company=CompanyFactory())

    res = super_client.delete(reverse("subscription-detail", args=[sub.pk]))

    assert res.status_code == 204
    assert not Subscription.objects.filter(pk=sub.pk).exists()


# ── /users/companies/<pk>/... (get_object_or_404 → selector) ─────────────────


@pytest.mark.parametrize(
    "route, method",
    [
        ("company-approve", "post"),
        ("company-toggle-status", "post"),
        ("company-reject", "post"),
        ("company-create-admin", "post"),
        ("company-admins", "get"),
        ("company-providers", "get"),
    ],
)
def test_company_actions_on_a_missing_company_are_404(super_client, route, method):
    res = getattr(super_client, method)(reverse(route, args=[MISSING_PK]))

    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_company_admins_and_providers_lists(super_client, company):
    admin = UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)
    provider = ProviderFactory(company=company)

    admins = super_client.get(reverse("company-admins", args=[company.pk]))
    providers = super_client.get(reverse("company-providers", args=[company.pk]))

    assert admins.status_code == 200
    assert [u["id"] for u in admins.json()] == [admin.id]
    assert providers.status_code == 200
    assert [p["id"] for p in providers.json()] == [provider.id]


# ── /users/math-templates/<pk>/ and /users/payroll-configs/<pk>/ ─────────────


def test_template_and_config_detail_404(super_client):
    for route in ("math-template-detail", "payroll-config-detail"):
        res = super_client.get(reverse(route, args=[MISSING_PK]))
        assert res.status_code == 404, route
        assert res.json()["error"]["code"] == "not_found", route


# ── POST /users/auth/register/ (duplicate e-mail check) ──────────────────────


def test_register_duplicate_email_is_a_field_error():
    UserFactory(email="taken@example.com")

    res = APIClient().post(
        reverse("users_register"),
        {
            "email": "taken@example.com",
            "username": "newname",
            "password": "Str0ng-Passw0rd!",
            "password_confirm": "Str0ng-Passw0rd!",
            "company_name": "X",
            "company_cnpj": "12.345.678/0001-90",
        },
        format="json",
    )

    assert res.status_code == 400
    assert res.json()["error"]["field_errors"] == {
        "email": [ErrorMessages.AUTH_EMAIL_ALREADY_REGISTERED]
    }
