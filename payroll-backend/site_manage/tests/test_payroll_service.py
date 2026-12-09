"""
Tests for `PayrollService` - creation, recalculation and the payroll state
machine (written when its coverage was 13%).

As in `test_payroll_calculator.py`, the expected values are derived from the
documented formulas. Where the service's real behaviour contradicts the
documented intent, the test marks a `DIVERGENCE` and pins the **current**
behaviour - changing it alters money paid, and that is a business decision.
"""

import calendar
from datetime import date
from decimal import Decimal

import pytest

from site_manage.application.commands.payroll_service import (
    PayrollService,
    calculate_month_days,
)
from site_manage.domain.exceptions import (
    InvalidPayrollInputError,
    PayrollAlreadyExistsError,
    PayrollNotEditableError,
    PayrollNotFoundError,
    PayrollTransitionError,
    ProviderNotFoundError,
)
from site_manage.infrastructure.models import (
    ItemType,
    Payroll,
    PayrollItem,
    PayrollStatus,
)
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def company():
    """A company that already has a payroll config (defaults: 50/20/100/40)."""
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def service(company):
    """The service bound to `company` (ADR 0017: there is no unscoped one)."""
    return PayrollService(company=company)


@pytest.fixture
def provider(company):
    """
    Default provider: R$ 5,000/month, 220h, a 40% advance, no voucher.

    hourly_rate = 5000 / 220 = 22.73
    advance     = 5000 x 40% = 2,000.00
    balance     = 3,000.00
    """
    return ProviderFactory(
        company=company,
        name="Base Provider",
        monthly_value=Decimal("5000.00"),
        monthly_hours=220,
        advance_enabled=True,
        advance_percentage=Decimal("40.00"),
        vt_enabled=False,
    )


# ==============================================================================
# calculate_month_days
# ==============================================================================


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        # Jan 2026: 31 days, 4 sundays (4,11,18,25) + Jan 1st (Thu) = 5 => 26 business
        ("01/2026", (26, 5)),
        ("2026-01", (26, 5)),
        # Feb 2026: 28 days, 4 sundays (1,8,15,22) => 24 business
        ("02/2026", (24, 4)),
        ("12/2025", (26, 5)),
    ],
)
def test_month_days_counts_business_and_non_business_days(ref, expected):
    assert calculate_month_days(ref) == expected


def test_month_days_total_matches_the_calendar_month():
    """Invariant: business + (sundays+holidays) = days in the month."""
    for month in range(1, 13):
        uteis, nao_uteis = calculate_month_days(f"{month:02d}/2026")
        assert uteis + nao_uteis == calendar.monthrange(2026, month)[1]


def test_month_days_accepts_both_formats_equally():
    assert calculate_month_days("03/2026") == calculate_month_days("2026-03")


# ==============================================================================
# create_payroll — caminho felizes
# ==============================================================================


def test_create_payroll_computes_and_persists_the_base_amounts(service, provider):
    """
    Minimal payroll: no hours, no manual discounts.

    hourly_rate     = 5000 / 220  = 22.73
    advance         = 5000 x 40%  = 2,000.00
    remaining_value = 5000 - 2000 = 3,000.00
    total_earnings  = 3,000.00
    """
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    payroll.refresh_from_db()
    assert payroll.pk is not None
    assert payroll.reference_month == "01/2026"
    assert payroll.status == PayrollStatus.DRAFT
    assert payroll.base_value == Decimal("5000.00")
    assert payroll.hourly_rate == Decimal("22.73")
    assert payroll.advance_value == Decimal("2000.00")
    assert payroll.remaining_value == Decimal("3000.00")
    assert payroll.total_earnings == Decimal("3000.00")
    assert payroll.closed_at is None
    assert payroll.paid_at is None


def test_create_payroll_without_voucher_still_charges_a_single_fare(
    service, provider
):
    """
    DIVERGENCE (reported, not fixed) - see the task T-03 report.

    The provider has `vt_enabled=False`, meaning they **do not get a transport
    voucher**. The payroll still comes out with a R$ 4.60 discount.

    Cause: `create_payroll` writes `vt_discount=provider.vt_fare` (a field
    marked DEPRECATED, default R$ 4.60) and `_calculate_payroll_values` has the
    branch `elif payroll.vt_discount > 0 and not provider.vt_enabled:`, which
    treats that amount as a "legacy manual voucher" and deducts it.

    Result: every provider without a voucher loses the price of **one** ride
    every month. Fixing it changes the net amount paid => a business decision.
    """
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    assert provider.vt_enabled is False
    assert payroll.vt_value == Decimal("4.60")
    assert payroll.total_discounts == Decimal("4.60")
    assert payroll.net_value == Decimal("2995.40")  # 3000,00 − 4,60


def test_create_payroll_with_overtime_holiday_and_night_hours(service, provider):
    """
    hourly_rate = 22,73
    overtime = 10h × (22,73 × 1,5) = 340,95
    holiday  =  8h × (22,73 × 2,0) = 363,68
    night    =  5h × (22,73 × 1,2) = 136,38
    dsr      = (340,95 + 363,68) / 26 × 5 = 135,51
    """
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
        holiday_hours=Decimal("8"),
        night_hours=Decimal("5"),
    )

    assert payroll.overtime_amount == Decimal("340.95")
    assert payroll.holiday_amount == Decimal("363.68")
    assert payroll.night_shift_amount == Decimal("136.38")
    assert payroll.dsr_amount == Decimal("135.51")


def test_create_payroll_deducts_lateness_and_absences(service, provider):
    """
    lateness = 60 min → 1h × 22,73 = 22,73
    absence  = 1/30 rule: 5000 / 30 × 2 = 333,33
    """
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        late_minutes=60,
        absence_days=2,
    )

    assert payroll.late_discount == Decimal("22.73")
    assert payroll.absence_discount == Decimal("333.33")


def test_create_payroll_without_advance_when_the_provider_gets_none(service, company):
    prov = ProviderFactory(
        company=company, monthly_value=Decimal("4000.00"), advance_enabled=False
    )
    payroll = service.create_payroll(provider_id=prov.id, reference_month="01/2026")

    assert payroll.advance_value == Decimal("0.00")
    assert payroll.remaining_value == Decimal("4000.00")


def test_create_payroll_honours_an_explicitly_supplied_advance(
    service, provider
):
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        advance_already_paid=Decimal("1500.00"),
    )

    assert payroll.advance_value == Decimal("1500.00")
    assert payroll.remaining_value == Decimal("3500.00")


def test_create_payroll_uses_the_providers_advance_percentage(service, company):
    prov = ProviderFactory(
        company=company,
        monthly_value=Decimal("5000.00"),
        advance_enabled=True,
        advance_percentage=Decimal("25.00"),
    )
    payroll = service.create_payroll(provider_id=prov.id, reference_month="01/2026")

    assert payroll.advance_value == Decimal("1250.00")  # 5000 × 25%


def test_create_payroll_with_voucher_enabled_and_no_absences_refunds_nothing(service, company):
    """
    With the voucher on and no absences there is no refund: the voucher is paid
    separately. `vt_value` holds the amount fed into the calculation (the
    refund), which is 0.
    """
    prov = ProviderFactory(
        company=company,
        monthly_value=Decimal("5000.00"),
        vt_enabled=True,
        vt_fare=Decimal("4.60"),
        vt_trips_per_day=4,
    )
    payroll = service.create_payroll(provider_id=prov.id, reference_month="01/2026")

    assert payroll.vt_value == Decimal("0.00")


def test_create_payroll_with_voucher_enabled_refunds_the_absence_days(service, company):
    """Refund = trips x fare x absence_days = 4 x 4.60 x 3 = 55.20."""
    prov = ProviderFactory(
        company=company,
        monthly_value=Decimal("5000.00"),
        vt_enabled=True,
        vt_fare=Decimal("4.60"),
        vt_trips_per_day=4,
    )
    payroll = service.create_payroll(
        provider_id=prov.id, reference_month="01/2026", absence_days=3
    )

    assert payroll.vt_value == Decimal("55.20")


def test_create_payroll_with_hired_date_applies_the_proportional_salary(service, company):
    """
    Hired on 01/20: 12 days out of 31.
    proportional = 5000 x 12 / 31 = 1,935.48, which becomes the calculation base.
    """
    prov = ProviderFactory(
        company=company, monthly_value=Decimal("5000.00"), advance_enabled=False
    )
    payroll = service.create_payroll(
        provider_id=prov.id,
        reference_month="01/2026",
        hired_date=date(2026, 1, 20),
    )

    assert payroll.worked_days == 12
    assert payroll.proportional_base_value == Decimal("1935.48")
    assert payroll.base_value == Decimal("1935.48")
    assert payroll.remaining_value == Decimal("1935.48")


def test_create_payroll_stores_the_notes(service, provider):
    payroll = service.create_payroll(
        provider_id=provider.id, reference_month="01/2026", notes="First payroll"
    )
    assert payroll.notes == "First payroll"


def test_create_payroll_uses_the_company_configuration_multipliers(service):
    """
    The company's configuration wins: 100% overtime ⇒ multiplier 2.0.
    hourly_rate = 5000/220 = 22,73 ⇒ 10h × 45,46 = 454,60
    """
    company = CompanyFactory()
    PayrollConfigurationFactory(
        company=company, overtime_percentage=Decimal("100.00")
    )
    prov = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))

    payroll = PayrollService(company=company).create_payroll(
        provider_id=prov.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    assert payroll.overtime_amount == Decimal("454.60")


def test_create_payroll_without_company_config_falls_back_to_the_default_template(service):
    """
    A company without a `payroll_config`: the service falls back to the
    `PayrollMathTemplate` flagged `is_default`, whose percentages are
    50/20/100 - that is, the same default multipliers (1.5 / 1.2 / 2.0).
    """
    company_without_config = CompanyFactory()
    prov = ProviderFactory(
        company=company_without_config, monthly_value=Decimal("5000.00")
    )

    payroll = PayrollService(company=company_without_config).create_payroll(
        provider_id=prov.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    assert payroll.overtime_amount == Decimal("340.95")  # 10 × (22,73 × 1,5)


# ==============================================================================
# create_payroll — errors
# ==============================================================================


def test_create_payroll_rejects_a_duplicate_payroll_in_the_same_month(service, provider):
    """Protege o `unique_together = ["provider", "reference_month"]`."""
    service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(PayrollAlreadyExistsError):
        service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    assert Payroll.objects.filter(provider=provider).count() == 1


def test_create_payroll_allows_the_same_provider_in_different_months(service, provider):
    service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.create_payroll(provider_id=provider.id, reference_month="02/2026")

    assert Payroll.objects.filter(provider=provider).count() == 2


def test_create_payroll_rejects_an_advance_above_the_monthly_value(service, provider):
    with pytest.raises(InvalidPayrollInputError):
        service.create_payroll(
            provider_id=provider.id,
            reference_month="01/2026",
            advance_already_paid=Decimal("9999.00"),
        )

    assert not Payroll.objects.exists()


def test_create_payroll_raises_not_found_for_an_unknown_provider(service):
    with pytest.raises(ProviderNotFoundError):
        service.create_payroll(provider_id=999999, reference_month="01/2026")


def test_create_payroll_is_atomic_nothing_persists_when_the_calculation_fails(
    service, company
):
    """
    Invalid data blows up inside the transaction: neither the payroll nor its
    items survive. `monthly_value=0` => `validate_input_data` fails the
    contract.
    """
    prov = ProviderFactory(
        company=company, monthly_value=Decimal("0.00"), advance_enabled=False
    )

    with pytest.raises(InvalidPayrollInputError):
        service.create_payroll(provider_id=prov.id, reference_month="01/2026")

    assert not Payroll.objects.exists()
    assert not PayrollItem.objects.exists()


# ==============================================================================
# _create_payroll_items
# ==============================================================================


def test_minimal_items_salary_advance_and_legacy_voucher(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    items = list(PayrollItem.objects.filter(payroll=payroll).order_by("description"))

    descriptions = [i.description for i in items]
    assert "Base salary (after the advance)" in descriptions
    assert any(d.startswith("Mid-month advance") for d in descriptions)

    salary = next(i for i in items if i.description.startswith("Base salary"))
    assert salary.type == ItemType.CREDIT
    assert salary.amount == Decimal("3000.00")

    advance = next(
        i for i in items if i.description.startswith("Mid-month advance")
    )
    assert advance.type == ItemType.DEBIT
    assert advance.amount == Decimal("2000.00")
    assert "40.00%" in advance.description


def test_items_detail_every_earning_and_discount(service, provider):
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
        holiday_hours=Decimal("8"),
        night_hours=Decimal("5"),
        late_minutes=60,
        absence_days=2,
        manual_discounts=Decimal("100.00"),
    )
    items = PayrollItem.objects.filter(payroll=payroll)
    by_description = {i.description: i for i in items}

    assert any(d.startswith("Overtime +50%") for d in by_description)
    assert any(d.startswith("Holidays worked") for d in by_description)
    assert any(d.startswith("Night-shift premium") for d in by_description)
    assert "DSR over overtime" in by_description
    assert any(d.startswith("Lateness") for d in by_description)
    assert any(d.startswith("Absences") for d in by_description)
    assert "Other discounts" in by_description

    assert by_description["Other discounts"].type == ItemType.DEBIT
    assert by_description["Other discounts"].amount == Decimal("100.00")
    assert by_description["DSR over overtime"].type == ItemType.CREDIT


def test_items_omit_zeroed_rows(service, provider):
    """With no hours and no manual discounts, no matching row shows up."""
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    descriptions = {
        i.description for i in PayrollItem.objects.filter(payroll=payroll)
    }

    assert not any(d.startswith("Overtime") for d in descriptions)
    assert not any(d.startswith("Lateness") for d in descriptions)
    assert "Other discounts" not in descriptions
    assert "DSR over overtime" not in descriptions


def test_voucher_item_describes_a_refund_when_there_are_absences(service, company):
    prov = ProviderFactory(
        company=company,
        monthly_value=Decimal("5000.00"),
        vt_enabled=True,
        vt_trips_per_day=4,
        vt_fare=Decimal("4.60"),
    )
    payroll = service.create_payroll(
        provider_id=prov.id, reference_month="01/2026", absence_days=3
    )

    item_vt = PayrollItem.objects.get(
        payroll=payroll, description__startswith="Unused transport voucher refund"
    )
    assert item_vt.type == ItemType.DEBIT
    assert item_vt.amount == Decimal("55.20")
    assert "3 days" in item_vt.description


def test_items_sum_reconciles_with_the_net_value(service, provider):
    """Accounting invariant: credits - debits = net_value."""
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
        late_minutes=30,
        manual_discounts=Decimal("50.00"),
    )
    items = PayrollItem.objects.filter(payroll=payroll)

    creditos = sum(i.amount for i in items if i.type == ItemType.CREDIT)
    debitos = sum(i.amount for i in items if i.type == ItemType.DEBIT)

    # The advance shows up as a debit among the items, but it is already
    # netted off the "Base salary (after the advance)" credit - hence adding
    # it back.
    assert creditos - debitos + payroll.advance_value == payroll.net_value


# ==============================================================================
# State machine - close_payroll
# ==============================================================================


def test_close_payroll_moves_draft_to_closed_and_stamps_the_date(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    closed = service.close_payroll(payroll.id)

    assert closed.status == PayrollStatus.CLOSED
    assert closed.closed_at is not None
    closed.refresh_from_db()
    assert closed.status == PayrollStatus.CLOSED


def test_close_payroll_rejects_an_already_closed_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)

    with pytest.raises(PayrollTransitionError):
        service.close_payroll(payroll.id)


def test_close_payroll_rejects_a_paid_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)
    service.mark_as_paid(payroll.id)

    with pytest.raises(PayrollTransitionError):
        service.close_payroll(payroll.id)


def test_close_payroll_raises_not_found_for_an_unknown_id(service):
    with pytest.raises(PayrollNotFoundError):
        service.close_payroll(999999)


# ==============================================================================
# State machine - mark_as_paid
# ==============================================================================


def test_mark_as_paid_moves_closed_to_paid_and_stamps_the_date(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)

    paid = service.mark_as_paid(payroll.id)

    assert paid.status == PayrollStatus.PAID
    assert paid.paid_at is not None
    assert paid.closed_at is not None


def test_mark_as_paid_rejects_a_draft_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(PayrollTransitionError):
        service.mark_as_paid(payroll.id)


def test_mark_as_paid_rejects_an_already_paid_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)
    service.mark_as_paid(payroll.id)

    with pytest.raises(PayrollTransitionError):
        service.mark_as_paid(payroll.id)


# ==============================================================================
# State machine - reopen_payroll
# ==============================================================================


def test_reopen_payroll_moves_closed_to_draft_and_clears_closed_at(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)

    reaberta = service.reopen_payroll(payroll.id)

    assert reaberta.status == PayrollStatus.DRAFT
    assert reaberta.closed_at is None


def test_reopen_payroll_rejects_a_paid_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)
    service.mark_as_paid(payroll.id)

    with pytest.raises(PayrollTransitionError):
        service.reopen_payroll(payroll.id)


def test_reopen_payroll_rejects_an_already_draft_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(PayrollTransitionError):
        service.reopen_payroll(payroll.id)


def test_full_cycle_draft_closed_draft_closed_paid(service, provider):
    """Every valid transition, in sequence."""
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    assert service.close_payroll(payroll.id).status == PayrollStatus.CLOSED
    assert service.reopen_payroll(payroll.id).status == PayrollStatus.DRAFT
    assert service.close_payroll(payroll.id).status == PayrollStatus.CLOSED
    assert service.mark_as_paid(payroll.id).status == PayrollStatus.PAID


# ==============================================================================
# recalculate_payroll
# ==============================================================================


def test_recalculate_updates_an_allowed_field_and_recomputes(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    assert payroll.overtime_amount == Decimal("0.00")

    recalculated = service.recalculate_payroll(
        payroll.id, overtime_hours_50=Decimal("10")
    )

    assert recalculated.overtime_hours_50 == Decimal("10")
    assert recalculated.overtime_amount == Decimal("340.95")
    assert recalculated.total_earnings > Decimal("3000.00")


def test_recalculate_rejects_a_field_outside_the_allowed_list(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(InvalidPayrollInputError):
        service.recalculate_payroll(payroll.id, net_value=Decimal("1.00"))


def test_recalculate_does_not_allow_changing_the_reference_month(service, provider):
    """`reference_month` is not in `allowed_fields` - it is the unique key."""
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(InvalidPayrollInputError):
        service.recalculate_payroll(payroll.id, reference_month="02/2026")


def test_recalculate_rejects_a_closed_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)

    with pytest.raises(PayrollNotEditableError):
        service.recalculate_payroll(payroll.id, overtime_hours_50=Decimal("5"))


def test_recalculate_rejects_a_paid_payroll(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.close_payroll(payroll.id)
    service.mark_as_paid(payroll.id)

    with pytest.raises(PayrollNotEditableError):
        service.recalculate_payroll(payroll.id, overtime_hours_50=Decimal("5"))


def test_recalculate_rebuilds_the_items_without_duplicating(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    before = PayrollItem.objects.filter(payroll=payroll).count()

    service.recalculate_payroll(payroll.id, overtime_hours_50=Decimal("10"))
    after = PayrollItem.objects.filter(payroll=payroll).count()

    # One new row (overtime) and one for DSR; no duplicates.
    assert after == before + 2
    assert (
        PayrollItem.objects.filter(
            payroll=payroll, description__startswith="Overtime"
        ).count()
        == 1
    )


def test_recalculate_swaps_provider_within_the_same_company(service, provider):
    other = ProviderFactory(
        company=provider.company,
        name="Another Provider",
        monthly_value=Decimal("8000.00"),
        advance_enabled=True,
        advance_percentage=Decimal("40.00"),
    )
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    recalculated = service.recalculate_payroll(payroll.id, provider_id=other.id)

    assert recalculated.provider_id == other.id
    assert recalculated.base_value == Decimal("8000.00")
    assert recalculated.advance_value == Decimal("3200.00")  # 8000 × 40%


def test_recalculate_rejects_a_provider_from_another_company(service, provider):
    """The multi-tenancy barrier, enforced inside the service."""
    other_company = CompanyFactory()
    PayrollConfigurationFactory(company=other_company)
    outsider = ProviderFactory(company=other_company)
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    with pytest.raises(ProviderNotFoundError):
        service.recalculate_payroll(payroll.id, provider_id=outsider.id)

    payroll.refresh_from_db()
    assert payroll.provider_id == provider.id


def test_recalculate_rejects_a_provider_that_already_has_a_payroll_that_month(service, provider):
    other = ProviderFactory(company=provider.company, name="Already Has A Payroll")
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    service.create_payroll(provider_id=other.id, reference_month="01/2026")

    with pytest.raises(PayrollAlreadyExistsError):
        service.recalculate_payroll(payroll.id, provider_id=other.id)


def test_recalculate_swapping_to_a_provider_without_advance_zeroes_the_amount(
    service, provider
):
    without_advance = ProviderFactory(
        company=provider.company,
        name="No Advance",
        monthly_value=Decimal("6000.00"),
        advance_enabled=False,
    )
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    recalculated = service.recalculate_payroll(
        payroll.id, provider_id=without_advance.id
    )

    assert recalculated.advance_value == Decimal("0.00")
    assert recalculated.remaining_value == Decimal("6000.00")


def test_recalculate_with_sync_provider_data_pulls_the_new_salary(service, provider):
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    provider.monthly_value = Decimal("7000.00")
    provider.save(update_fields=["monthly_value"])

    recalculated = service.recalculate_payroll(payroll.id, sync_provider_data=True)

    assert recalculated.base_value == Decimal("7000.00")
    assert recalculated.advance_value == Decimal("2800.00")  # 7000 × 40%
    assert recalculated.remaining_value == Decimal("4200.00")


def test_recalculate_without_sync_keeps_the_base_frozen(service, provider):
    """Without `sync_provider_data`, swapping the provider leaves the payroll alone."""
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")

    provider.monthly_value = Decimal("7000.00")
    provider.save(update_fields=["monthly_value"])

    recalculated = service.recalculate_payroll(payroll.id, notes="no sync")

    assert recalculated.base_value == Decimal("5000.00")
    assert recalculated.notes == "no sync"


def test_recalculate_accepts_hired_date_when_there_is_no_advance(service, company):
    prov = ProviderFactory(
        company=company, monthly_value=Decimal("5000.00"), advance_enabled=False
    )
    payroll = service.create_payroll(provider_id=prov.id, reference_month="01/2026")

    recalculated = service.recalculate_payroll(payroll.id, hired_date=date(2026, 1, 20))

    assert recalculated.worked_days == 12
    assert recalculated.proportional_base_value == Decimal("1935.48")
    assert recalculated.base_value == Decimal("1935.48")


def test_recalculate_with_hired_date_breaks_when_the_advance_exceeds_the_base(
    service, provider
):
    """
    BUG FOUND BY THIS TEST (reported, not fixed) - task T-03.

    Scenario: a payroll already created with a R$ 2,000 advance (40% of
    R$ 5,000). The admin later supplies the hiring date (01/20), which makes
    the proportional base R$ 1,935.48 - **less than the advance already paid**.

    `_calculate_payroll_values` recomputes the percentage as
    `advance_value / base_value × 100` = 2000 / 1935,48 × 100 = 103.33%,
    and `calculate_advance` rejects any percentage above 100.

    Today's result: `InvalidPayrollInputError`, a 400 (a 500 before ADR 0017).
    Finding N-4 in docs/BACKLOG.md.

    Which rule is correct (cap the advance at the proportional base, scale it
    down proportionally, or refuse with a 400 domain error) is a **business
    decision** - it changes money already advanced to a person. This test pins
    the current behaviour so that any change is deliberate.
    """
    payroll = service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    assert payroll.advance_value == Decimal("2000.00")

    with pytest.raises(ValueError, match="Percentage must be between 0 and 100"):
        service.recalculate_payroll(payroll.id, hired_date=date(2026, 1, 20))


def test_create_payroll_with_hired_date_and_advance_has_the_same_defect(
    service, company
):
    """
    Same cause as the previous test, on the **creation** path: a provider who
    receives an advance and is hired mid-month cannot have a payroll
    created at all — the advance (40% of the full monthly value) exceeds the
    proportional base.

    Reported together with the previous one; not fixed here.
    """
    prov = ProviderFactory(
        company=company,
        monthly_value=Decimal("5000.00"),
        advance_enabled=True,
        advance_percentage=Decimal("40.00"),
    )

    with pytest.raises(ValueError, match="Percentage must be between 0 and 100"):
        service.create_payroll(
            provider_id=prov.id,
            reference_month="01/2026",
            hired_date=date(2026, 1, 20),
        )

    assert not Payroll.objects.exists()


def test_recalculate_raises_not_found_for_an_unknown_id(service):
    with pytest.raises(PayrollNotFoundError):
        service.recalculate_payroll(999999, overtime_hours_50=Decimal("1"))


# ==============================================================================
# get_payroll_details
# ==============================================================================


def test_get_payroll_details_returns_the_full_shape(service, provider):
    payroll = service.create_payroll(
        provider_id=provider.id,
        reference_month="01/2026",
        overtime_hours_50=Decimal("10"),
    )

    detalhes = service.get_payroll_details(payroll.id)

    assert detalhes["id"] == payroll.id
    assert detalhes["reference_month"] == "01/2026"
    assert detalhes["status"] == PayrollStatus.DRAFT
    assert detalhes["provider"] == {
        "id": provider.id,
        "name": provider.name,
        "role": provider.role,
    }
    assert set(detalhes["hours"]) == {
        "overtime_50",
        "holiday",
        "night",
        "late_minutes",
        "absence",
    }
    assert set(detalhes["earnings"]) == {
        "overtime",
        "holiday",
        "night_shift",
        "dsr",
        "total",
    }
    assert set(detalhes["discounts"]) == {"late", "absence", "vt", "manual", "total"}
    assert detalhes["earnings"]["overtime"] == Decimal("340.95")
    assert detalhes["net_value"] == payroll.net_value
    assert len(detalhes["items"]) == PayrollItem.objects.filter(
        payroll=payroll
    ).count()


def test_get_payroll_details_raises_not_found_for_an_unknown_id(service):
    with pytest.raises(PayrollNotFoundError):
        service.get_payroll_details(999999)
