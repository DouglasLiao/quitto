"""
Tests for the payroll calculation engine
(`site_manage.domain.payroll_calculator`).

This is the system's financial core and it sat at **0% coverage**
(task T-02 of REFACTORING_PLAN).

The principle followed here: the expected values are **derived from the
formulas documented** in the module's own docstrings, not copied from the
code's output. Where the code diverged from its docstring, the test records the
divergence explicitly with a `DIVERGENCE` marker and characterises the
**current** behaviour - fixing a calculation changes amounts paid to real
people, and that is the business owner's decision, not this refactoring's.

No test here touches the database: these are pure functions (except
`calculate_worked_days`, which consults the Brazilian calendar through
workalendar, but not the database).
"""

from datetime import date
from decimal import Decimal

import pytest

from site_manage.domain.payroll_calculator import (
    DEFAULT_MONTHLY_HOURS,
    DEFAULT_HOLIDAY_MULTIPLIER,
    DEFAULT_OVERTIME_MULTIPLIER,
    DEFAULT_NIGHT_SHIFT_MULTIPLIER,
    DEFAULT_ADVANCE_PERCENTAGE,
    calculate_advance,
    calculate_night_shift_premium,
    calculate_lateness_discount,
    calculate_absence_discount,
    calculate_absence_discount_per_day,
    calculate_worked_days,
    calculate_dsr,
    calculate_transport_voucher_refund,
    calculate_full_payroll,
    calculate_overtime_pay,
    calculate_holiday_pay,
    calculate_proportional_salary,
    calculate_balance_after_advance,
    calculate_total_discounts,
    calculate_total_earnings,
    calculate_transport_voucher,
    calculate_hourly_rate,
    calculate_net_value,
    validate_input_data,
)

pytestmark = pytest.mark.unit

CENTAVO = Decimal("0.01")


def _assert_money(value, expected: str):
    """Check a monetary value and, while at it, that it is quantised to cents."""
    assert isinstance(value, Decimal)
    assert value == Decimal(expected)
    assert value.as_tuple().exponent == -2, f"{value!r} is not in cents"


# ==============================================================================
# CONSTANTS
# ==============================================================================


def test_module_default_constants():
    """The constants back every default - pinned by this test."""
    assert DEFAULT_MONTHLY_HOURS == 220
    assert DEFAULT_ADVANCE_PERCENTAGE == Decimal("40.00")
    assert DEFAULT_OVERTIME_MULTIPLIER == Decimal("1.5")
    assert DEFAULT_HOLIDAY_MULTIPLIER == Decimal("2.0")
    assert DEFAULT_NIGHT_SHIFT_MULTIPLIER == Decimal("1.20")


# ==============================================================================
# calculate_hourly_rate - formula: monthly_value / monthly_hours
# ==============================================================================


def test_hourly_rate_docstring_example():
    _assert_money(calculate_hourly_rate(Decimal("2200"), 220), "10.00")


def test_hourly_rate_defaults_to_220h_workload():
    assert calculate_hourly_rate(Decimal("2200")) == calculate_hourly_rate(
        Decimal("2200"), DEFAULT_MONTHLY_HOURS
    )


def test_hourly_rate_rounds_to_cents():
    # 5000 / 220 = 22.7272... → 22.73 (Decimal's ROUND_HALF_EVEN)
    _assert_money(calculate_hourly_rate(Decimal("5000"), 220), "22.73")


@pytest.mark.parametrize("value", [Decimal("0"), Decimal("-1")])
def test_hourly_rate_rejects_non_positive_contract(value):
    with pytest.raises(ValueError, match="must be greater than zero"):
        calculate_hourly_rate(value, 220)


@pytest.mark.parametrize("workload", [0, -10])
def test_hourly_rate_rejects_non_positive_workload(workload):
    with pytest.raises(ValueError, match="Monthly workload"):
        calculate_hourly_rate(Decimal("2200"), workload)


# ==============================================================================
# calculate_advance - formula: monthly_value * percentage / 100
# ==============================================================================


def test_advance_docstring_example():
    _assert_money(calculate_advance(Decimal("2200"), Decimal("40")), "880.00")


def test_advance_defaults_to_40_percent():
    _assert_money(calculate_advance(Decimal("2200")), "880.00")


@pytest.mark.parametrize(
    ("percentage", "expected"),
    [
        (Decimal("0"), "0.00"),
        (Decimal("50"), "1100.00"),
        (Decimal("100"), "2200.00"),
        (Decimal("33.33"), "733.26"),
    ],
)
def test_advance_bounds_and_fractional_percentage(percentage, expected):
    _assert_money(calculate_advance(Decimal("2200"), percentage), expected)


@pytest.mark.parametrize("percentage", [Decimal("-0.01"), Decimal("100.01")])
def test_advance_rejects_percentage_outside_0_to_100(percentage):
    with pytest.raises(ValueError, match="must be between 0 and 100"):
        calculate_advance(Decimal("2200"), percentage)


# ==============================================================================
# calculate_balance_after_advance - formula: monthly - advance
# ==============================================================================


def test_balance_after_advance_docstring_example():
    _assert_money(
        calculate_balance_after_advance(Decimal("2200"), Decimal("880")), "1320.00"
    )


def test_balance_after_advance_can_go_negative():
    """This function does not validate: `validate_input_data` does."""
    _assert_money(
        calculate_balance_after_advance(Decimal("1000"), Decimal("1500")), "-500.00"
    )


# ==============================================================================
# HOURLY EARNINGS
# ==============================================================================


def test_overtime_formula_hours_x_rate_x_multiplier():
    # 10h × (R$10,00 × 1,5) = R$150,00
    _assert_money(
        calculate_overtime_pay(Decimal("10"), Decimal("10"), Decimal("1.5")), "150.00"
    )


def test_overtime_defaults_to_1_5_multiplier():
    assert calculate_overtime_pay(Decimal("10"), Decimal("10")) == Decimal("150.00")


def test_overtime_fractional_hours():
    # 1,5h × (R$10,00 × 1,5) = R$22,50
    _assert_money(
        calculate_overtime_pay(Decimal("1.5"), Decimal("10"), Decimal("1.5")), "22.50"
    )


def test_overtime_zero_hours_yields_zero():
    _assert_money(calculate_overtime_pay(Decimal("0"), Decimal("10")), "0.00")


def test_overtime_rejects_negative_hours():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_overtime_pay(Decimal("-1"), Decimal("10"))


def test_overtime_accepts_multiplier_below_1_without_error():
    """Characterisation: the module explicitly chooses not to block (`pass`)."""
    _assert_money(
        calculate_overtime_pay(Decimal("10"), Decimal("10"), Decimal("0.5")), "50.00"
    )


def test_holiday_formula_hours_x_rate_x_multiplier():
    # 8h × (R$10,00 × 2,0) = R$160,00
    _assert_money(
        calculate_holiday_pay(Decimal("8"), Decimal("10"), Decimal("2.0")), "160.00"
    )


def test_holiday_defaults_to_2_0_multiplier():
    assert calculate_holiday_pay(Decimal("8"), Decimal("10")) == Decimal("160.00")


def test_holiday_rejects_negative_hours():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_holiday_pay(Decimal("-1"), Decimal("10"))


def test_night_shift_formula_hours_x_rate_x_multiplier():
    """
    DIVERGENCE (reported, not fixed) - see the task T-02 report.

    The function is called a "night-shift premium" and the default multiplier is
    1.20 ("20%"), yet the result is the **whole** hour paid at 1.2x
    (R$12.00/h), not a 20% premium (R$2.00/h). Since night hours are normally
    already inside the contracted monthly workload, paying them again at 1.2x
    pays 120% extra, not 20%.

    If the intent is to pay only the premium, the correct multiplier would be
    0.20 - but that changes amounts paid and **requires a business decision**.
    This test pins the CURRENT behaviour so that any future change is always
    deliberate and visible.
    """
    _assert_money(
        calculate_night_shift_premium(Decimal("10"), Decimal("10"), Decimal("1.20")),
        "120.00",
    )


def test_night_shift_defaults_to_1_20_multiplier():
    assert calculate_night_shift_premium(Decimal("10"), Decimal("10")) == Decimal("120.00")


def test_night_shift_rejects_negative_hours():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_night_shift_premium(Decimal("-1"), Decimal("10"))


# ==============================================================================
# calculate_dsr - formula: (overtime + holidays) / business_days * (sundays+holidays)
# ==============================================================================


def test_dsr_docstring_example():
    # (220 + 160) / 25 × 6 = 15,20 × 6 = 91,20
    _assert_money(calculate_dsr(Decimal("220"), Decimal("160"), 25, 6), "91.20")


def test_dsr_is_zero_without_overtime_or_holidays():
    _assert_money(calculate_dsr(Decimal("0"), Decimal("0"), 25, 6), "0.00")


def test_dsr_is_zero_without_sundays_or_holidays():
    _assert_money(calculate_dsr(Decimal("220"), Decimal("160"), 25, 0), "0.00")


def test_dsr_with_holidays_only_and_no_overtime():
    # (0 + 250) / 25 × 5 = 50,00
    _assert_money(calculate_dsr(Decimal("0"), Decimal("250"), 25, 5), "50.00")


def test_dsr_rejects_non_positive_business_days():
    with pytest.raises(ValueError, match="Business days"):
        calculate_dsr(Decimal("220"), Decimal("160"), 0, 6)


# ==============================================================================
# TOTALS AND FINAL AMOUNT
# ==============================================================================


def test_total_earnings_docstring_example():
    # 1320 + 150 + 160 + 25 + 40 = 1695,00
    _assert_money(
        calculate_total_earnings(
            Decimal("1320"),
            Decimal("150"),
            Decimal("160"),
            Decimal("25"),
            Decimal("40"),
        ),
        "1695.00",
    )


def test_total_discounts_docstring_example():
    # 5 + 80 + 202,40 + 0 = 287,40
    _assert_money(
        calculate_total_discounts(
            Decimal("5"), Decimal("80"), Decimal("202.40"), Decimal("0")
        ),
        "287.40",
    )


def test_net_value_docstring_example():
    # 1695 - 300,73 = 1394,27
    _assert_money(
        calculate_net_value(Decimal("1695"), Decimal("300.73")), "1394.27"
    )


def test_net_value_can_be_negative_when_discounts_exceed_earnings():
    """Characterisation: there is no floor at zero. Discounts > earnings => negative."""
    _assert_money(calculate_net_value(Decimal("100"), Decimal("250")), "-150.00")


# ==============================================================================
# DISCOUNTS
# ==============================================================================


def test_lateness_discount_docstring_example():
    # 30 min = 0,5h × R$10,00 = R$5,00
    _assert_money(calculate_lateness_discount(30, Decimal("10")), "5.00")


def test_lateness_discount_zero_minutes():
    _assert_money(calculate_lateness_discount(0, Decimal("10")), "0.00")


def test_lateness_discount_single_minute_rounds_to_cents():
    # 1/60 × 10 = 0,1666... → 0,17
    _assert_money(calculate_lateness_discount(1, Decimal("10")), "0.17")


def test_lateness_discount_rejects_negative_minutes():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_lateness_discount(-1, Decimal("10"))


def test_absence_discount_per_hour_docstring_example():
    # 8h × R$10,00 = R$80,00
    _assert_money(calculate_absence_discount(Decimal("8"), Decimal("10")), "80.00")


def test_absence_discount_per_hour_rejects_negative_hours():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_absence_discount(Decimal("-1"), Decimal("10"))


def test_absence_discount_per_day_docstring_example():
    # Contractual rule: ALWAYS /30. 2200 / 30 = 73.333... -> 73.33
    _assert_money(calculate_absence_discount_per_day(1, Decimal("2200")), "73.33")


def test_absence_discount_per_day_always_divides_by_30():
    """The 1/30 rule is fixed: February (28d) and January (31d) give the same value."""
    assert calculate_absence_discount_per_day(3, Decimal("3000")) == Decimal("300.00")


def test_absence_discount_per_day_zero_days():
    _assert_money(calculate_absence_discount_per_day(0, Decimal("2200")), "0.00")


def test_absence_discount_per_day_rejects_negative_days():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_absence_discount_per_day(-1, Decimal("2200"))


# ==============================================================================
# TRANSPORT VOUCHER
# ==============================================================================


@pytest.mark.parametrize(
    ("trips", "fare", "days", "expected"),
    [
        (4, "4.60", 22, "404.80"),  # docstring example: full month
        (4, "4.60", 21, "386.40"),  # docstring example: 1 absence
        (4, "4.60", 11, "202.40"),  # docstring example: mid-month hiring
        (2, "4.60", 22, "202.40"),  # outbound OR return only
        (6, "4.60", 22, "607.20"),  # with a connection (3 rides)
        (4, "4.60", 0, "0.00"),  # no day worked
    ],
)
def test_transport_voucher_formula_trips_x_fare_x_days(trips, fare, days, expected):
    _assert_money(
        calculate_transport_voucher(trips, Decimal(fare), days), expected
    )


@pytest.mark.parametrize("trips", [0, -1])
def test_transport_voucher_rejects_non_positive_trips(trips):
    with pytest.raises(ValueError, match="trips_per_day"):
        calculate_transport_voucher(trips, Decimal("4.60"), 22)


@pytest.mark.parametrize("fare", [Decimal("0"), Decimal("-1")])
def test_transport_voucher_rejects_non_positive_fare(fare):
    with pytest.raises(ValueError, match="fare"):
        calculate_transport_voucher(4, fare, 22)


def test_transport_voucher_rejects_negative_days():
    with pytest.raises(ValueError, match="worked_days"):
        calculate_transport_voucher(4, Decimal("4.60"), -1)


def test_voucher_refund_formula_trips_x_fare_x_absence_days():
    # 4 × 4,60 × 2 = 36,80
    _assert_money(calculate_transport_voucher_refund(4, Decimal("4.60"), 2), "36.80")


@pytest.mark.parametrize("absence_days", [0, -3])
def test_voucher_refund_without_absences_returns_zero_quietly(absence_days):
    """Unlike `calculate_transport_voucher`, the refund does **not** raise."""
    _assert_money(calculate_transport_voucher_refund(4, Decimal("4.60"), absence_days), "0.00")


@pytest.mark.parametrize(("viagens", "tarifa"), [(0, "4.60"), (4, "0")])
def test_voucher_refund_invalid_params_return_zero_quietly(viagens, tarifa):
    _assert_money(calculate_transport_voucher_refund(viagens, Decimal(tarifa), 2), "0.00")


# ==============================================================================
# PROPORTIONAL SALARY
# ==============================================================================


def test_proportional_salary_docstring_example():
    # Started on 01/20; January has 31 days -> worked 20..31 = 12 days
    # 2200 x 12 / 31 = 851.6129... -> 851.61
    value, worked_days, month_days = calculate_proportional_salary(
        Decimal("2200"), date(2026, 1, 20), "01/2026"
    )
    _assert_money(value, "851.61")
    assert worked_days == 12
    assert month_days == 31


def test_proportional_salary_accepts_yyyy_mm_format():
    assert calculate_proportional_salary(
        Decimal("2200"), date(2026, 1, 20), "2026-01"
    ) == calculate_proportional_salary(Decimal("2200"), date(2026, 1, 20), "01/2026")


def test_proportional_salary_first_day_pays_the_whole_month():
    value, worked_days, month_days = calculate_proportional_salary(
        Decimal("2200"), date(2026, 1, 1), "01/2026"
    )
    _assert_money(value, "2200.00")
    assert (worked_days, month_days) == (31, 31)


def test_proportional_salary_last_day_pays_a_single_day():
    value, worked_days, _ = calculate_proportional_salary(
        Decimal("3100"), date(2026, 1, 31), "01/2026"
    )
    assert worked_days == 1
    _assert_money(value, "100.00")


def test_proportional_salary_leap_february_uses_29_days():
    _, _, month_days = calculate_proportional_salary(
        Decimal("2900"), date(2028, 2, 10), "02/2028"
    )
    assert month_days == 29


@pytest.mark.parametrize(
    ("start_date", "ref"),
    [
        (date(2026, 2, 20), "01/2026"),  # different month
        (date(2025, 1, 20), "01/2026"),  # different year
    ],
)
def test_proportional_salary_rejects_date_outside_reference_month(start_date, ref):
    with pytest.raises(ValueError, match="does not belong to month"):
        calculate_proportional_salary(Decimal("2200"), start_date, ref)


# ==============================================================================
# WORKED DAYS (depends on the Brazilian calendar - workalendar)
# ==============================================================================


def test_worked_days_full_month_without_absences():
    """
    DIVERGENCE (reported, not fixed) - see the task T-02 report.

    The docstring gives `calculate_worked_days('01/2026') == 25` as an example.
    The real value is **26**, and the **code is right**: January 2026 has 31
    days, 4 sundays (the 4th, 11th, 18th and 25th) and 1 holiday that is not a
    sunday (January 1st, a Thursday), so 31 - 5 = 26 business days. It is the
    docstring's example that is stale.

    Impact: none in money on its own, but `business_days` feeds the DSR.
    """
    assert calculate_worked_days("01/2026") == 26


def test_worked_days_accepts_yyyy_mm_format():
    assert calculate_worked_days("2026-01") == calculate_worked_days("01/2026")


def test_worked_days_subtracts_absences():
    assert calculate_worked_days("01/2026", absence_days=1) == 25
    assert calculate_worked_days("01/2026", absence_days=6) == 20


def test_worked_days_never_goes_negative():
    """More absences than business days => 0, never negative (`max(0, ...)`)."""
    assert calculate_worked_days("01/2026", absence_days=999) == 0


def test_worked_days_mid_month_hiring_is_prorated_over_business_days():
    """
    DIVERGENCE (reported, not fixed) - see the task T-02 report.

    The parameter's docstring gives
    `calculate_worked_days('01/2026', hired_date=date(2026,1,20)) == 12`
    ("worked only from the 20th to the 31st"), but the implementation converts
    calendar days into proportional **business** days - exactly as its own
    inline comment says: `int(12 / 31 x 26) = 10`.

    In other words, the docstring and the function's own body disagree. The
    real value is 10.

    **Real** financial impact: this number multiplies the transport voucher.
    With 4 trips at a R$ 4.60 fare, 10 days come to R$ 184.00 while 12 days
    would come to R$ 220.80 - a R$ 36.80 difference per mid-month hiring.
    Which of the two is the correct rule is a business decision.
    """
    assert calculate_worked_days("01/2026", hired_date=date(2026, 1, 20)) == 10


def test_worked_days_mid_month_hiring_combined_with_absences():
    # 10 proportional business days - 2 absences = 8
    assert (
        calculate_worked_days(
            "01/2026", absence_days=2, hired_date=date(2026, 1, 20)
        )
        == 8
    )


def test_worked_days_rejects_negative_absences():
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_worked_days("01/2026", absence_days=-1)


# ==============================================================================
# validate_input_data
# ==============================================================================


def test_validation_accepts_valid_input():
    result = validate_input_data(
        {
            "monthly_contract_value": Decimal("2200"),
            "overtime_hours": Decimal("10"),
            "late_minutes": 30,
        }
    )
    assert result == {"valid": True, "errors": []}


def test_validation_missing_fields_use_defaults_and_only_flag_the_contract():
    """Empty dict: only the contract value (default 0) breaks a rule."""
    result = validate_input_data({})
    assert result["valid"] is False
    assert result["errors"] == ["Contract value must be greater than zero"]


@pytest.mark.parametrize(
    ("field_name", "value", "fragment"),
    [
        ("monthly_contract_value", Decimal("0"), "Contract value"),
        ("overtime_hours", Decimal("-1"), "Overtime hours"),
        ("holiday_hours", Decimal("-1"), "Holiday hours"),
        ("night_hours", Decimal("-1"), "Night hours"),
        ("absence_hours", Decimal("-1"), "Absence hours"),
        ("late_minutes", -1, "Late minutes"),
        ("advance_percentage", Decimal("101"), "Advance percentage"),
        ("advance_percentage", Decimal("-1"), "Advance percentage"),
    ],
)
def test_validation_detects_each_invalid_field(field_name, value, fragment):
    data_in = {"monthly_contract_value": Decimal("2200"), field_name: value}
    result = validate_input_data(data_in)
    assert result["valid"] is False
    assert any(fragment in error for error in result["errors"])


def test_validation_rejects_advance_greater_than_contract():
    result = validate_input_data(
        {
            "monthly_contract_value": Decimal("2200"),
            "advance_value": Decimal("2500"),
        }
    )
    assert result["valid"] is False
    assert any("Advance cannot be greater" in e for e in result["errors"])


def test_validation_accumulates_multiple_errors():
    result = validate_input_data(
        {
            "monthly_contract_value": Decimal("0"),
            "overtime_hours": Decimal("-5"),
            "late_minutes": -10,
        }
    )
    assert result["valid"] is False
    assert len(result["errors"]) == 3


# ==============================================================================
# calculate_full_payroll - end-to-end orchestration
# ==============================================================================


def test_full_payroll_minimal_case_salary_and_advance_only():
    """
    A R$ 2,200 contract, a 40% advance, no hours and no discounts.

    hourly_rate          = 2200 / 220            = 10,00
    advance        = 2200 × 40%            = 880,00
    balance             = 2200 − 880            = 1320,00
    total_earnings     = 1320 + 0 + 0 + 0 + 0  = 1320,00
    total_discounts     = 0
    net_value           = 1320,00
    """
    r = calculate_full_payroll(monthly_contract_value=Decimal("2200"))

    _assert_money(r["hourly_rate"], "10.00")
    _assert_money(r["advance"], "880.00")
    _assert_money(r["balance_after_advance"], "1320.00")
    _assert_money(r["total_earnings"], "1320.00")
    _assert_money(r["total_discounts"], "0.00")
    _assert_money(r["gross_value"], "1320.00")
    _assert_money(r["net_value"], "1320.00")


def test_full_payroll_returns_every_contract_key():
    """The output dict feeds `_calculate_payroll_values`: its shape is pinned."""
    r = calculate_full_payroll(monthly_contract_value=Decimal("2200"))
    assert set(r) == {
        "hourly_rate",
        "advance",
        "balance_after_advance",
        "overtime_pay",
        "holiday_pay",
        "night_shift_premium",
        "dsr",
        "total_earnings",
        "lateness_discount",
        "absence_discount",
        "transport_voucher",
        "manual_discounts",
        "total_discounts",
        "gross_value",
        "net_value",
    }


def test_full_payroll_with_earnings_discounts_and_dsr():
    """
    Integrated case, each part checked against the documented formula.

    hourly_rate      = 2200 / 220                       = 10,00
    advance    = 2200 × 40%                       = 880,00
    balance         = 1320,00
    overtime        = 10h × (10,00 × 1,5)              = 150,00
    holiday         = 8h  × (10,00 × 2,0)              = 160,00
    night           = 5h  × (10,00 × 1,2)              =  60,00
    dsr             = (150 + 160) / 22 × 8             = 112,73
    earnings       = 1320 + 150 + 160 + 112,73 + 60   = 1802,73
    lateness        = 30min → 0,5h × 10,00             =   5,00
    absence (1/30)  = 2200 / 30 × 1                    =  73,33
    discounts       = 5,00 + 73,33 + 202,40 + 50,00    = 330,73
    net_value         = 1802,73 − 330,73                 = 1472,00
    """
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"),
        advance_percentage=Decimal("40"),
        overtime_hours=Decimal("10"),
        holiday_hours=Decimal("8"),
        night_hours=Decimal("5"),
        late_minutes=30,
        transport_voucher=Decimal("202.40"),
        manual_discounts=Decimal("50"),
        month_business_days=22,
        month_sundays_and_holidays=8,
        absence_days=1,
    )

    _assert_money(r["overtime_pay"], "150.00")
    _assert_money(r["holiday_pay"], "160.00")
    _assert_money(r["night_shift_premium"], "60.00")
    _assert_money(r["dsr"], "112.73")
    _assert_money(r["total_earnings"], "1802.73")
    _assert_money(r["lateness_discount"], "5.00")
    _assert_money(r["absence_discount"], "73.33")
    _assert_money(r["total_discounts"], "330.73")
    _assert_money(r["net_value"], "1472.00")


def test_full_payroll_absence_days_takes_precedence_over_absence_hours():
    """
    Module rule: when `absence_days > 0`, the 1/30 rule applies and
    `absence_hours` is **ignored**.

    With absence_days=1: 2200/30 = 73.33 (not 8h x 10.00 = 80.00).
    """
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"),
        absence_days=1,
        absence_hours=Decimal("8"),
    )
    _assert_money(r["absence_discount"], "73.33")


def test_full_payroll_without_absence_days_falls_back_to_hours():
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"),
        absence_days=0,
        absence_hours=Decimal("8"),
    )
    _assert_money(r["absence_discount"], "80.00")


def test_full_payroll_honours_the_company_custom_multipliers():
    """
    Multipliers come from the company's `PayrollConfiguration`.
    With 2.0 / 3.0 / 1.5: 10h×20 = 200; 10h×30 = 300; 10h×15 = 150.
    """
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"),
        overtime_hours=Decimal("10"),
        holiday_hours=Decimal("10"),
        night_hours=Decimal("10"),
        overtime_multiplier=Decimal("2.0"),
        holiday_multiplier=Decimal("3.0"),
        night_shift_multiplier=Decimal("1.5"),
    )
    _assert_money(r["overtime_pay"], "200.00")
    _assert_money(r["holiday_pay"], "300.00")
    _assert_money(r["night_shift_premium"], "150.00")


def test_full_payroll_custom_workload_changes_the_hourly_rate():
    # 2200 / 176 = 12,50
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"), monthly_hours=176
    )
    _assert_money(r["hourly_rate"], "12.50")


def test_full_payroll_transport_voucher_flows_into_the_discounts():
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"), transport_voucher=Decimal("404.80")
    )
    _assert_money(r["transport_voucher"], "404.80")
    _assert_money(r["total_discounts"], "404.80")


def test_full_payroll_gross_value_equals_total_earnings():
    """Characterisation: `gross_value` is an alias of `total_earnings`."""
    r = calculate_full_payroll(
        monthly_contract_value=Decimal("2200"), overtime_hours=Decimal("10")
    )
    assert r["gross_value"] == r["total_earnings"]


def test_full_payroll_raises_valueerror_on_invalid_input():
    with pytest.raises(ValueError, match="Invalid data"):
        calculate_full_payroll(monthly_contract_value=Decimal("0"))


def test_full_payroll_raises_valueerror_for_negative_hours():
    with pytest.raises(ValueError, match="Invalid data"):
        calculate_full_payroll(
            monthly_contract_value=Decimal("2200"), overtime_hours=Decimal("-1")
        )


def test_full_payroll_error_message_aggregates_every_problem():
    with pytest.raises(ValueError) as exc:
        calculate_full_payroll(
            monthly_contract_value=Decimal("2200"),
            overtime_hours=Decimal("-1"),
            late_minutes=-5,
        )
    assert "Overtime hours" in str(exc.value)
    assert "Late minutes" in str(exc.value)
