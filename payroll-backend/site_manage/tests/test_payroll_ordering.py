"""
Regression tests for the chronological ordering of payrolls (task T-06).

The bug: `Payroll.reference_month` is a `CharField("MM/YYYY")` and it was used
as `ordering`. Sorting it as text produced, for the months 01/2026, 02/2026,
11/2025 and 12/2025 in DESC:

    ['12/2025', '11/2025', '02/2026', '01/2026']

that is, December 2025 showed up as the most recent payroll, ahead of February
2026. Any listing that crossed a year boundary came out wrong.

The fix adds `reference_date` (a derived, indexed date) and orders by it. Two
contracts must be preserved, and both are tested here:

1. `reference_month` remains the public field name and the uniqueness key;
2. the API payload **does not change** — `reference_date` appears in no
   response at all.
"""

import importlib
from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps as app_registry
from django.urls import reverse
from rest_framework.test import APIClient

from site_manage.application.commands.payroll_service import PayrollService
from site_manage.domain.exceptions import PayrollAlreadyExistsError
from site_manage.domain.payroll_calculator import reference_month_to_date
from site_manage.infrastructure.models import Payroll
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db

# Deliberately out of order and crossing a year boundary — exactly the case
# that lexicographic ordering got wrong.
MONTHS = ["11/2025", "01/2026", "12/2025", "02/2026"]
MONTHS_IN_DESC_ORDER = ["02/2026", "01/2026", "12/2025", "11/2025"]


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def provider(company):
    return ProviderFactory(
        company=company,
        name="Sole Provider",
        monthly_value=Decimal("5000.00"),
        advance_enabled=False,
    )


@pytest.fixture
def payrolls(provider):
    """One payroll per month in `MONTHS`, created out of order."""
    service = PayrollService(company=provider.company)
    return [
        service.create_payroll(provider_id=provider.id, reference_month=month)
        for month in MONTHS
    ]


@pytest.fixture
def client_admin(company):
    user = UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# ==============================================================================
# reference_month_to_date (domain helper)
# ==============================================================================


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("01/2026", date(2026, 1, 1)),
        ("12/2025", date(2025, 12, 1)),
        ("2026-01", date(2026, 1, 1)),
        ("2025-12", date(2025, 12, 1)),
        ("  03/2026  ", date(2026, 3, 1)),  # tolerates whitespace
        ("1/2026", date(2026, 1, 1)),  # month without a leading zero
    ],
)
def test_reference_month_to_date_converts_the_accepted_formats(payload, expected):
    assert reference_month_to_date(payload) == expected


@pytest.mark.parametrize(
    "payload",
    ["", None, "january", "13/2026", "00/2026", "2026", "01-02-2026", 42],
)
def test_reference_month_to_date_rejects_invalid_input(payload):
    with pytest.raises(ValueError):
        reference_month_to_date(payload)


def test_reference_month_to_date_sorts_chronologically_where_text_failed():
    """Proof of the bug: as text the order is wrong, as a date it is right."""
    assert sorted(MONTHS, reverse=True) == [
        "12/2025",
        "11/2025",
        "02/2026",
        "01/2026",
    ]
    assert (
        sorted(MONTHS, key=reference_month_to_date, reverse=True)
        == MONTHS_IN_DESC_ORDER
    )


# ==============================================================================
# Filling in reference_date
# ==============================================================================


def test_create_payroll_fills_in_reference_date(provider):
    payroll = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id, reference_month="01/2026"
    )
    payroll.refresh_from_db()
    assert payroll.reference_date == date(2026, 1, 1)


def test_recalculate_payroll_keeps_reference_date_consistent(provider):
    service = PayrollService(company=provider.company)
    payroll = service.create_payroll(
        provider_id=provider.id, reference_month="12/2025"
    )

    recalculated = service.recalculate_payroll(
        payroll.id, overtime_hours_50=Decimal("5")
    )

    assert recalculated.reference_date == date(2025, 12, 1)


def test_no_payroll_created_by_the_service_has_a_null_reference_date(payrolls):
    assert Payroll.objects.filter(reference_date__isnull=True).count() == 0


def test_reference_date_always_matches_reference_month(payrolls):
    """Invariant: the two fields never diverge."""
    for payroll in Payroll.objects.all():
        assert payroll.reference_date == reference_month_to_date(
            payroll.reference_month
        )


# ==============================================================================
# The model's default ordering
# ==============================================================================


def test_the_models_default_ordering_is_chronological_descending(payrolls):
    order = list(Payroll.objects.values_list("reference_month", flat=True))
    assert order == MONTHS_IN_DESC_ORDER


def test_the_default_ordering_is_no_longer_lexicographic(payrolls):
    """An explicit lock against the regression: the wrong order cannot return."""
    order = list(Payroll.objects.values_list("reference_month", flat=True))
    lexicographic_order = sorted(MONTHS, reverse=True)
    assert order != lexicographic_order


def test_february_2026_comes_before_december_2025(payrolls):
    """The concrete case that was inverted."""
    order = list(Payroll.objects.values_list("reference_month", flat=True))
    assert order.index("02/2026") < order.index("12/2025")


# ==============================================================================
# The API contract
# ==============================================================================


def test_the_api_listing_returns_payrolls_in_chronological_order(
    client_admin, payrolls
):
    response = client_admin.get(reverse("payroll-list"))

    assert response.status_code == 200
    data_in = response.data["results"] if "results" in response.data else response.data
    assert [item["reference_month"] for item in data_in] == MONTHS_IN_DESC_ORDER


def test_the_api_payload_does_not_expose_reference_date(client_admin, payrolls):
    """
    Contract preserved: the derived field is internal. Leaking it into the
    response would be an unapproved contract change.
    """
    response = client_admin.get(reverse("payroll-list"))
    data_in = response.data["results"] if "results" in response.data else response.data

    assert data_in, "the listing must not be empty in this test"
    for item in data_in:
        assert "reference_date" not in item
        assert "reference_month" in item


def test_the_api_detail_does_not_expose_reference_date(client_admin, payrolls):
    response = client_admin.get(reverse("payroll-detail", args=[payrolls[0].id]))

    assert response.status_code == 200
    assert "reference_date" not in response.data
    assert response.data["reference_month"] == payrolls[0].reference_month


def test_filtering_by_reference_month_still_works(client_admin, payrolls):
    """The public filter key did not change."""
    response = client_admin.get(reverse("payroll-list"), {"reference_month": "01/2026"})

    data_in = response.data["results"] if "results" in response.data else response.data
    assert [item["reference_month"] for item in data_in] == ["01/2026"]


def test_unique_together_stays_on_reference_month(provider):
    """
    `reference_date` did NOT become a uniqueness key: the constraint is still
    (provider, reference_month), as before.
    """
    service = PayrollService(company=provider.company)
    service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(PayrollAlreadyExistsError):
        service.create_payroll(provider_id=provider.id, reference_month="01/2026")


# ==============================================================================
# Data migration 0005 — backfill over pre-existing rows
# ==============================================================================
#
# The test database starts empty, so the real backfill runs against zero rows.
# These tests exercise the migration function directly, with rows that already
# exist and have a null `reference_date` — which is the situation of a
# production database at deploy time.


def _migration_0005():
    """Import the migration by name (it starts with a digit, so it is not a
    normal importable module)."""
    return importlib.import_module(
        "site_manage.migrations.0005_backfill_payroll_reference_date"
    )


def test_migration_0005_fills_in_pre_existing_payrolls(payrolls):
    _mod = _migration_0005()

    # Simulates the state before the migration: the column exists but is null.
    Payroll.objects.update(reference_date=None)
    assert Payroll.objects.filter(reference_date__isnull=True).count() == len(MONTHS)

    _mod.backfill(app_registry, None)

    assert Payroll.objects.filter(reference_date__isnull=True).count() == 0
    for payroll in Payroll.objects.all():
        assert payroll.reference_date == reference_month_to_date(
            payroll.reference_month
        )


def test_migration_0005_is_idempotent(payrolls):
    _mod = _migration_0005()

    before = dict(Payroll.objects.values_list("id", "reference_date"))
    _mod.backfill(app_registry, None)  # runs again, with nothing pending
    assert dict(Payroll.objects.values_list("id", "reference_date")) == before


def test_migration_0005_does_not_abort_on_an_unreadable_reference_month(
    provider, caplog
):
    """
    A corrupted row must not break the deploy: it stays null and the reason
    goes to the log, with the ID, for manual repair.
    """
    _mod = _migration_0005()

    row = PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id, reference_month="01/2026"
    )
    # Writes an invalid value straight to the database, bypassing the service.
    Payroll.objects.filter(pk=row.pk).update(
        reference_month="xx/xxxx", reference_date=None
    )

    with caplog.at_level("WARNING"):
        _mod.backfill(app_registry, None)

    row.refresh_from_db()
    assert row.reference_date is None
    assert any("unreadable reference_month" in r.message for r in caplog.records)


def test_migration_0005_parse_in_isolation():
    """The migration's parsing function is independent of application code."""
    _mod = _migration_0005()

    assert _mod._parse("01/2026") == date(2026, 1, 1)
    assert _mod._parse("2025-12") == date(2025, 12, 1)
    for invalid in ["", None, "13/2026", "00/2026", "01/1800", "abc", 7]:
        assert _mod._parse(invalid) is None
