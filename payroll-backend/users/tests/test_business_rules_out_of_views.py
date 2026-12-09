"""
Characterization of the `users` rules that move out of the API layer.

Written **before** the change and green against the old code, where the
approve/reject/delete orchestration lived in the views, the subscription
status lived in the serializer and the integration module queried models.
"""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core.messages import ErrorMessages, SuccessMessages
from site_manage.infrastructure.models import PayrollConfiguration
from testing.factories import (
    CompanyFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)
from users.models import Company, PlanType, Subscription, UserRole

pytestmark = pytest.mark.django_db

MANAGER = "users.application.commands.company_manager.CompanyManager"


@pytest.fixture(autouse=True)
def _clear_throttle_history():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def super_client():
    client = APIClient()
    client.force_authenticate(UserFactory(company=None, role=UserRole.SUPER_ADMIN))
    return client


def _error(res):
    return res.json()["error"]


# ── DELETE /users/companies/<pk>/ ────────────────────────────────────────────


def test_the_platform_company_cannot_be_deleted(super_client):
    platform = Company.objects.filter(pk=1).first() or CompanyFactory(id=1)

    res = super_client.delete(reverse("company-detail", args=[platform.id]))

    assert res.status_code == 403
    assert _error(res)["message"] == ErrorMessages.COMPANY_SUPER_ADMIN_UNDELETABLE
    assert Company.objects.filter(pk=1).exists()


def test_any_other_company_can_be_deleted(super_client):
    Company.objects.filter(pk=1).first() or CompanyFactory(id=1)
    company = CompanyFactory()

    res = super_client.delete(reverse("company-detail", args=[company.id]))

    assert res.status_code == 204
    assert not Company.objects.filter(pk=company.id).exists()


# ── POST /users/companies/<pk>/approve/ ──────────────────────────────────────


@mock.patch(f"{MANAGER}.notify_approval")
def test_approve_activates_provisions_and_notifies(notify, super_client):
    company = CompanyFactory(is_active=False)

    res = super_client.post(reverse("company-approve", args=[company.id]))

    assert res.status_code == 200
    assert res.json() == {
        "message": SuccessMessages.COMPANY_APPROVED,
        "company_name": company.name,
    }
    company.refresh_from_db()
    assert company.is_active
    assert Subscription.objects.get(company=company).is_active
    assert PayrollConfiguration.objects.filter(company=company).exists()
    notify.assert_called_once()
    assert notify.call_args.kwargs["company"].pk == company.pk


@mock.patch(f"{MANAGER}.notify_approval")
def test_approve_reactivates_an_existing_subscription(notify, super_client):
    company = CompanyFactory(is_active=False)
    sub = SubscriptionFactory(company=company, is_active=False)

    res = super_client.post(reverse("company-approve", args=[company.id]))

    assert res.status_code == 200
    sub.refresh_from_db()
    assert sub.is_active
    assert Subscription.objects.filter(company=company).count() == 1


@mock.patch(f"{MANAGER}.notify_approval")
def test_approve_an_active_company_is_200_without_notifying(notify, super_client):
    company = CompanyFactory(is_active=True)

    res = super_client.post(reverse("company-approve", args=[company.id]))

    assert res.status_code == 200
    assert res.json() == {"message": SuccessMessages.COMPANY_ALREADY_ACTIVE}
    notify.assert_not_called()


def test_approve_unknown_company_is_404(super_client):
    assert super_client.post(reverse("company-approve", args=[999_999])).status_code == 404


# ── POST /users/companies/<pk>/reject/ ───────────────────────────────────────


def test_reject_notifies_first_then_deletes(super_client):
    company = CompanyFactory(is_active=False)
    seen = {}

    def _notify(*, company):
        # The admin is looked up from the company, so it must still exist.
        seen["existed"] = Company.objects.filter(pk=company.pk).exists()

    with mock.patch(f"{MANAGER}.notify_rejection", side_effect=_notify):
        res = super_client.post(reverse("company-reject", args=[company.id]))

    assert res.status_code == 200
    assert res.json() == {
        "message": SuccessMessages.COMPANY_REJECTED,
        "company_name": company.name,
    }
    assert seen == {"existed": True}
    assert not Company.objects.filter(pk=company.pk).exists()


# ── POST /users/companies/<pk>/toggle-status/ ────────────────────────────────


def test_toggle_status_flips_the_flag(super_client):
    company = CompanyFactory(is_active=True)
    url = reverse("company-toggle-status", args=[company.id])

    first = super_client.post(url).json()
    second = super_client.post(url).json()

    assert first["is_active"] is False
    assert first["message"] == SuccessMessages.COMPANY_DEACTIVATED
    assert second["is_active"] is True
    assert second["message"] == SuccessMessages.COMPANY_ACTIVATED


# ── POST /users/auth/register/ ───────────────────────────────────────────────


@mock.patch(f"{MANAGER}.notify_registration")
def test_register_provisions_config_and_trial_and_notifies(notify):
    body = {
        "email": "owner@example.com",
        "username": "owner",
        "password": "Str0ng-Passw0rd!",
        "password_confirm": "Str0ng-Passw0rd!",
        "company_name": "Acme",
        "company_cnpj": "12.345.678/0001-90",
    }

    res = APIClient().post(reverse("users_register"), body, format="json")

    assert res.status_code == 201, res.json()
    company = Company.objects.get(name="Acme")
    assert not company.is_active
    assert PayrollConfiguration.objects.filter(company=company).exists()
    sub = Subscription.objects.get(company=company)
    assert sub.plan_type == PlanType.TRIAL
    assert sub.end_date == timezone.now().date() + timedelta(days=90)
    notify.assert_called_once()


# ── GET /users/companies/<pk>/providers/ ─────────────────────────────────────


def test_company_providers_lists_only_that_company(super_client):
    company = CompanyFactory()
    mine = ProviderFactory.create_batch(2, company=company)
    ProviderFactory(company=CompanyFactory())

    res = super_client.get(reverse("company-providers", args=[company.id]))

    assert res.status_code == 200
    assert sorted(row["id"] for row in res.json()) == sorted(p.id for p in mine)


# ── Company counters and subscription status labels ──────────────────────────


def test_company_detail_counters(super_client):
    company = CompanyFactory()
    UserFactory.create_batch(2, company=company, role=UserRole.CUSTOMER_ADMIN)
    UserFactory(company=company, role=UserRole.PROVIDER)
    ProviderFactory.create_batch(3, company=company)

    res = super_client.get(reverse("company-detail", args=[company.id]))

    assert res.status_code == 200
    assert res.json()["admin_count"] == 2
    assert res.json()["provider_count"] == 3


@pytest.mark.parametrize(
    "is_active, end_offset, label",
    [
        (False, None, "Inativa"),
        (True, -1, "Expirada"),
        (True, 0, "Ativa"),
        (True, None, "Ativa"),
    ],
)
def test_subscription_status_display(super_client, is_active, end_offset, label):
    today = timezone.now().date()
    end_date = None if end_offset is None else today + timedelta(days=end_offset)
    sub = SubscriptionFactory(is_active=is_active, end_date=end_date)

    res = super_client.get(reverse("subscription-detail", args=[sub.id]))

    assert res.status_code == 200
    assert res.json()["status_display"] == label


# ── GET /users/super-admin/stats/ ────────────────────────────────────────────


def test_super_admin_stats(super_client):
    today = timezone.now().date()
    live = CompanyFactory(is_active=True)
    SubscriptionFactory(
        company=live, price=Decimal("99.90"), end_date=today + timedelta(days=5)
    )
    expired = CompanyFactory(is_active=True)
    SubscriptionFactory(
        company=expired, price=Decimal("50.00"), end_date=today - timedelta(days=1)
    )
    CompanyFactory(is_active=False)
    ProviderFactory.create_batch(2, company=live)

    res = super_client.get(reverse("super-admin-stats"))

    assert res.status_code == 200
    body = res.json()
    assert body["total_companies"] == Company.objects.count()
    assert body["total_providers"] == 2
    assert body["active_subscriptions"] == 1
    assert Decimal(str(body["mrr"])) == Decimal("99.90")
    assert body["pending_approvals"] == Company.objects.filter(is_active=False).count()
