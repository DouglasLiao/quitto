"""
T-21: database invariants for money and percentages.

Three things are pinned here:

1. The PostgreSQL CHECK constraints really reject invalid values, including on
   `.update()` (the path `bulk-vt-fare` uses), which skips every validator.
2. The API answers an out-of-range value with a 400 in the standard envelope.
   Without serializer validation the constraint itself would fire and the
   client would get a 500 for a plain input mistake.
3. A payroll whose discounts exceed its earnings can still be created, with a
   negative net value - see finding N-7 in docs/BACKLOG.md. Migration 0009
   briefly constrained `net_value >= 0`, which turned that case into an
   IntegrityError (HTTP 500). Whether a negative net should be allowed,
   clamped or rejected is a business decision, so 0010 restores the behaviour
   that existed before 0009 and this test locks it.
"""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.infrastructure.models import (
    PayrollConfiguration,
    PayrollMathTemplate,
    Provider,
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


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    SubscriptionFactory(company=company)
    return company


def _client(company, role):
    client = APIClient()
    client.force_authenticate(user=UserFactory(company=company, role=role))
    return client


def _assert_rejected_by_the_database(queryset, **values):
    with pytest.raises(IntegrityError), transaction.atomic():
        queryset.update(**values)


# ── 1. Constraints at the database level ─────────────────────────────────────


@pytest.mark.parametrize(
    "values",
    [
        {"monthly_value": Decimal("-0.01")},
        {"vt_fare": Decimal("-0.01")},
        {"advance_percentage": Decimal("-1")},
        {"advance_percentage": Decimal("100.01")},
    ],
)
def test_provider_constraints_hold_on_bulk_update(company, values):
    ProviderFactory(company=company)
    _assert_rejected_by_the_database(Provider.objects.all(), **values)


@pytest.mark.parametrize("model", [PayrollConfiguration, PayrollMathTemplate])
@pytest.mark.parametrize(
    "values",
    [
        {"overtime_percentage": Decimal("-1")},
        {"holiday_percentage": Decimal("-1")},
        {"night_shift_percentage": Decimal("-1")},
        {"advance_percentage": Decimal("100.01")},
    ],
)
def test_configuration_and_template_constraints_hold(company, model, values):
    assert model.objects.exists()  # the default template is seeded by 0006
    _assert_rejected_by_the_database(model.objects.all(), **values)


def test_boundary_values_are_accepted(company):
    provider = ProviderFactory(
        company=company,
        monthly_value=Decimal("0.00"),
        vt_fare=Decimal("0.00"),
        advance_percentage=Decimal("100.00"),
    )
    Provider.objects.filter(pk=provider.pk).update(advance_percentage=Decimal("0"))


# ── 2. The API answers 400, not 500 ──────────────────────────────────────────


def _provider_body(**overrides):
    body = {
        "name": "Provider",
        "role": "Dev",
        "monthly_value": "1000.00",
        "advance_percentage": "40.00",
        "vt_fare": "4.60",
    }
    body.update(overrides)
    return body


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("monthly_value", "-1.00", ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ("vt_fare", "-0.50", ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ("advance_percentage", "-5", ErrorMessages.VALIDATION_PERCENTAGE_OUT_OF_RANGE),
        ("advance_percentage", "150", ErrorMessages.VALIDATION_PERCENTAGE_OUT_OF_RANGE),
    ],
)
def test_provider_create_rejects_out_of_range_values(company, field, value, message):
    client = _client(company, UserRole.CUSTOMER_ADMIN)
    before = Provider.objects.count()

    res = client.post(
        reverse("provider-list-create"), _provider_body(**{field: value}), format="json"
    )

    assert res.status_code == 400
    assert res.json()["error"]["code"] == "validation_error"
    assert res.json()["error"]["field_errors"] == {field: [message]}
    assert Provider.objects.count() == before


def test_provider_update_rejects_a_negative_monthly_value(company):
    provider = ProviderFactory(company=company)
    client = _client(company, UserRole.CUSTOMER_ADMIN)

    res = client.patch(
        reverse("provider-detail", args=[provider.pk]),
        {"monthly_value": "-10.00"},
        format="json",
    )

    assert res.status_code == 400
    provider.refresh_from_db()
    assert provider.monthly_value == Decimal("5000.00")


def test_provider_accepts_the_brl_layout_and_boundaries(company):
    client = _client(company, UserRole.CUSTOMER_ADMIN)

    res = client.post(
        reverse("provider-list-create"),
        _provider_body(
            monthly_value="1.000,00", vt_fare="0,00", advance_percentage="100"
        ),
        format="json",
    )

    assert res.status_code == 201, res.json()


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("overtime_percentage", "-1", ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ("holiday_percentage", "-1", ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ("night_shift_percentage", "-1", ErrorMessages.VALIDATION_NEGATIVE_VALUE),
        ("advance_percentage", "101", ErrorMessages.VALIDATION_PERCENTAGE_OUT_OF_RANGE),
    ],
)
def test_template_and_config_reject_out_of_range_values(company, field, value, message):
    client = _client(company, UserRole.SUPER_ADMIN)
    template = PayrollMathTemplate.objects.first()
    config = PayrollConfiguration.objects.get(company=company)

    for url in (
        reverse("math-template-detail", args=[template.pk]),
        reverse("payroll-config-detail", args=[config.pk]),
    ):
        res = client.patch(url, {field: value}, format="json")
        assert res.status_code == 400, url
        assert res.json()["error"]["field_errors"] == {field: [message]}, url


def test_overtime_above_100_percent_is_still_allowed(company):
    # Only the advance is capped at 100%; overtime/holiday premiums above 100%
    # are legitimate (the default holiday premium is exactly 100%).
    client = _client(company, UserRole.SUPER_ADMIN)
    config = PayrollConfiguration.objects.get(company=company)

    res = client.patch(
        reverse("payroll-config-detail", args=[config.pk]),
        {"overtime_percentage": "150", "holiday_percentage": "200"},
        format="json",
    )

    assert res.status_code == 200, res.json()


# ── 3. Negative net value: behaviour before 0009 is restored (N-7) ───────────


def test_payroll_with_discounts_above_earnings_is_created_with_negative_net(company):
    provider = ProviderFactory(
        company=company,
        monthly_value=Decimal("3000.00"),
        advance_percentage=Decimal("40"),
    )

    payroll = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id,
        reference_month="01/2025",
        absence_days=20,
        manual_discounts=Decimal("500"),
    )

    payroll.refresh_from_db()
    assert payroll.net_value < 0
    assert payroll.net_value == payroll.total_earnings - payroll.total_discounts
