"""
Domain errors reach the client with the right status and key (A1, E1-E3), and
commands enforce the tenant themselves (A2, A3).

Written before the fix. Against the old code:
- E1: PATCH on a closed payroll answered 500 (an unhandled `ValueError`);
- E3: a duplicate month answered a generic 400 (`payroll_operation_failed`);
- invalid transitions answered the same generic 400;
- PATCH on a draft only worked inside the test transaction: outside one,
  `select_for_update` raised `TransactionManagementError` (the misplaced
  `@transaction.atomic`), so the transactional test below failed.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.domain.exceptions import (
    PayrollNotFoundError,
    ProviderNotFoundError,
)
from site_manage.infrastructure.models import Payroll
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def admin_client(company):
    client = APIClient()
    client.force_authenticate(UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN))
    return client


@pytest.fixture
def service(company):
    return PayrollService(company=company)


@pytest.fixture
def draft(company, service):
    return service.create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )


def _error(res):
    return res.json()["error"]


# ── E1: editing a payroll that is not a draft ───────────────────────────────


def test_patch_closed_payroll_is_409_not_500(admin_client, service, draft):
    service.close_payroll(draft.id)

    res = admin_client.patch(
        reverse("payroll-detail", args=[draft.id]), {"overtime_hours_50": "1"}, format="json"
    )

    assert res.status_code == 409
    assert _error(res)["code"] == "conflict"
    assert _error(res)["message"] == ErrorMessages.PAYROLL_EDIT_ONLY_DRAFT


@pytest.mark.django_db(transaction=True)
def test_patch_draft_works_outside_a_test_transaction():
    # No surrounding transaction, as in production (ATOMIC_REQUESTS is off).
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    client = APIClient()
    client.force_authenticate(UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN))
    payroll = PayrollService(company=company).create_payroll(
        provider_id=ProviderFactory(company=company).id, reference_month="01/2026"
    )

    res = client.patch(
        reverse("payroll-detail", args=[payroll.id]), {"overtime_hours_50": "2"}, format="json"
    )

    assert res.status_code == 200, res.json()
    assert Decimal(res.json()["overtime_hours_50"]) == Decimal("2")


# ── E3: duplicate month ─────────────────────────────────────────────────────


def test_duplicate_month_is_409_with_its_own_key(admin_client, company):
    provider = ProviderFactory(company=company)
    url = reverse("payroll-calculate")
    body = {"provider_id": provider.id, "reference_month": "01/2026"}

    assert admin_client.post(url, body, format="json").status_code == 201
    res = admin_client.post(url, body, format="json")

    assert res.status_code == 409
    assert _error(res)["message"] == ErrorMessages.PAYROLL_ALREADY_EXISTS
    assert Payroll.objects.filter(provider=provider).count() == 1


# ── Invalid transitions ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "setup, action",
    [
        ([], "mark-paid"),  # draft -> paid skips closing
        ([], "reopen"),  # already a draft
        (["close"], "close"),  # already closed
        (["close", "mark-paid"], "reopen"),  # paid is final
    ],
)
def test_invalid_transition_is_409(admin_client, draft, setup, action):
    url = reverse("payroll-transition", args=[draft.id])
    for step in setup:
        assert admin_client.post(url, {"action": step}, format="json").status_code == 200

    res = admin_client.post(url, {"action": action}, format="json")

    assert res.status_code == 409
    assert _error(res)["message"] == ErrorMessages.PAYROLL_INVALID_TRANSITION


def test_valid_transitions_still_work(admin_client, draft):
    url = reverse("payroll-transition", args=[draft.id])
    for action, expected in [
        ("close", "CLOSED"),
        ("reopen", "DRAFT"),
        ("close", "CLOSED"),
        ("mark-paid", "PAID"),
    ]:
        res = admin_client.post(url, {"action": action}, format="json")
        assert res.status_code == 200
        assert res.json()["status"] == expected


def test_deprecated_close_route_reports_the_same_conflict(admin_client, service, draft):
    service.close_payroll(draft.id)

    res = admin_client.post(reverse("payroll-close", args=[draft.id]))

    assert res.status_code == 409
    assert _error(res)["message"] == ErrorMessages.PAYROLL_INVALID_TRANSITION


# ── A2: commands enforce the tenant ─────────────────────────────────────────


def test_commands_cannot_reach_another_tenants_payroll(draft):
    intruder = PayrollService(company=CompanyFactory())

    for command in ("close_payroll", "mark_as_paid", "reopen_payroll"):
        with pytest.raises(PayrollNotFoundError):
            getattr(intruder, command)(draft.id)
    with pytest.raises(PayrollNotFoundError):
        intruder.recalculate_payroll(draft.id, overtime_hours_50=Decimal("1"))
    with pytest.raises(PayrollNotFoundError):
        intruder.delete_payroll(draft.id)

    draft.refresh_from_db()
    assert draft.status == "DRAFT"


def test_create_refuses_another_tenants_provider(service):
    with pytest.raises(ProviderNotFoundError):
        service.create_payroll(
            provider_id=ProviderFactory(company=CompanyFactory()).id,
            reference_month="01/2026",
        )


def test_patch_switching_to_another_tenants_provider_is_404(admin_client, draft):
    res = admin_client.patch(
        reverse("payroll-detail", args=[draft.id]),
        {"provider_id": ProviderFactory(company=CompanyFactory()).id},
        format="json",
    )

    assert res.status_code == 404
    assert _error(res)["message"] == ErrorMessages.PROVIDER_NOT_FOUND
