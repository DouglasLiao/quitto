"""
Payroll calculation module for Brazilian service providers (PJ / "Pessoa Jurídica").

This module holds pure functions that compute payroll amounts following custom
contractual rules. Those rules include concepts such as overtime, DSR (weekly
paid rest) and night-shift premium, which are NOT legal obligations for a PJ
contract — here they are purely contractual.

IMPORTANT: this system targets PJ contracts, not CLT employment. "Overtime" and
"DSR" are handled as commercial/contractual rules only, with no Brazilian labour
law backing.
"""

import calendar
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, TypedDict

from workalendar.america import Brazil

from site_manage.domain.exceptions import InvalidPayrollInputError

# ==============================================================================
# DEFAULT CONSTANTS (legacy / fallbacks)
# ==============================================================================

DEFAULT_MONTHLY_HOURS = 220  # hours/month
DEFAULT_ADVANCE_PERCENTAGE = Decimal("40.00")  # 40%

# Defaults kept for backwards compatibility
DEFAULT_OVERTIME_MULTIPLIER = Decimal("1.5")
DEFAULT_HOLIDAY_MULTIPLIER = Decimal("2.0")
DEFAULT_NIGHT_SHIFT_MULTIPLIER = Decimal("1.20")


# ==============================================================================
# BASE FUNCTIONS
# ==============================================================================


def reference_month_to_date(reference_month: str) -> date:
    """
    Convert the reference month into a `date` on the first day of that month.

    `reference_month` is a `CharField` ("MM/YYYY"), so it sorts as TEXT:
    `['12/2025', '11/2025', '02/2026', '01/2026']`. This function produces the
    chronological key stored in `Payroll.reference_date` (task T-06).

    Accepts both formats the rest of this module accepts.

    Args:
        reference_month: "MM/YYYY" or "YYYY-MM"

    Returns:
        `date(year, month, 1)`

    Raises:
        ValueError: if the format or the values are invalid

    Example:
        >>> reference_month_to_date('01/2026')
        datetime.date(2026, 1, 1)
        >>> reference_month_to_date('2026-01')
        datetime.date(2026, 1, 1)
    """
    if not reference_month or not isinstance(reference_month, str):
        raise InvalidPayrollInputError(f"Invalid reference month: {reference_month!r}")

    text = reference_month.strip()

    try:
        if "/" in text:
            month_str, year_str = text.split("/")
        elif "-" in text:
            year_str, month_str = text.split("-")
        else:
            raise ValueError  # caught right below
        month, year = int(month_str), int(year_str)
    except (ValueError, TypeError):
        raise InvalidPayrollInputError(
            f"Invalid reference month format: {reference_month!r}. "
            "Use MM/YYYY or YYYY-MM."
        ) from None

    if not 1 <= month <= 12:
        raise InvalidPayrollInputError(f"Month out of the 1-12 range: {reference_month!r}")

    return date(year, month, 1)


def calculate_proportional_salary(
    monthly_salary: Decimal,
    start_date,  # date object
    reference_month: str,
) -> tuple:
    """
    Compute the proportional salary based on the start date within the month.

    When a provider starts mid-month, the salary must be proportional to the days
    actually worked.

    Args:
        monthly_salary: full monthly salary agreed in the contract
        start_date: the date the provider started (date object)
        reference_month: reference month (format: MM/YYYY or YYYY-MM)

    Returns:
        Tuple of (proportional_salary, worked_days, total_month_days)

    Raises:
        ValueError: if the start date does not belong to the reference month

    Example:
        >>> from datetime import date
        >>> # Provider started on 01/20, the month has 31 days
        >>> calculate_proportional_salary(Decimal('2200'), date(2026, 1, 20), '01/2026')
        (Decimal('851.61'), 12, 31)  # 12 worked days out of 31
    """
    # Parse reference_month
    if "/" in reference_month:
        month, year = reference_month.split("/")
        month = int(month)
        year = int(year)
    else:
        year, month = reference_month.split("-")
        year = int(year)
        month = int(month)

    # Check that the start date falls in the right month
    if start_date.month != month or start_date.year != year:
        raise InvalidPayrollInputError(
            f"Start date {start_date} does not belong to month {reference_month}"
        )

    # Total days in the month
    total_month_days = monthrange(year, month)[1]

    # Worked days (from the start day through the end of the month, inclusive)
    # Example: started on the 20th, month has 31 days -> days 20, 21, ..., 31 = 12 days
    worked_days = total_month_days - start_date.day + 1

    # Proportional salary
    # Formula: (salary x worked_days) / total_month_days
    proportional_salary = (
        monthly_salary * Decimal(worked_days) / Decimal(total_month_days)
    ).quantize(Decimal("0.01"))

    return proportional_salary, worked_days, total_month_days


def calculate_month_days(reference_month: str) -> tuple[int, int]:
    """
    Count business days and sundays+holidays in a month using the official
    Brazilian calendar.

    IMPORTANT: this system is PJ-only. Holidays are taken into account solely to
    compute the contractual DSR, never for CLT labour obligations.

    Args:
        reference_month: month as YYYY-MM or MM/YYYY

    Returns:
        (business_days, sundays_and_holidays)
    """
    if "/" in reference_month:
        month, year = map(int, reference_month.split("/"))
    else:
        year, month = map(int, reference_month.split("-"))

    cal = Brazil()
    _, num_days = calendar.monthrange(year, month)

    business_days = 0
    sundays = 0
    holidays = 0

    for day in range(1, num_days + 1):
        current_date = datetime(year, month, day).date()
        if current_date.weekday() == 6:
            sundays += 1
        elif cal.is_holiday(current_date):
            holidays += 1
        else:
            business_days += 1

    return business_days, sundays + holidays


def calculate_worked_days(
    reference_month: str,
    absence_days: int = 0,
    hired_date=None,
) -> int:
    """
    Compute the days actually worked, accounting for absences and mid-month hiring.

    This function feeds the transport voucher calculation, since the voucher must
    be proportional to the days the provider actually showed up for work.

    Args:
        reference_month: reference month (MM/YYYY or YYYY-MM)
        absence_days: number of absence days in the month
        hired_date: hiring date (date object), when hired mid-month

    Returns:
        Number of days actually worked (used for the transport voucher)

    Raises:
        ValueError: on invalid input

    Example:
        >>> # Regular month, no absences, no mid-month hiring
        >>> calculate_worked_days('01/2026')
        25  # 25 business days in January 2026

        >>> # Month with 1 absence
        >>> calculate_worked_days('01/2026', absence_days=1)
        24  # 25 - 1 = 24 days

        >>> # Hired on the 20th (12 days left)
        >>> from datetime import date
        >>> calculate_worked_days('01/2026', hired_date=date(2026, 1, 20))
        12  # Worked only from the 20th to the 31st
    """

    if absence_days < 0:
        raise InvalidPayrollInputError("Absence days cannot be negative")

    # Parse reference month
    if "/" in reference_month:
        month, year = reference_month.split("/")
        month, year = int(month), int(year)
    else:
        year, month = reference_month.split("-")
        year, month = int(year), int(month)

    # Get total business days in month
    reference_str = (
        f"{month:02d}/{year}" if "/" in reference_month else f"{year}-{month:02d}"
    )
    business_days, _ = calculate_month_days(reference_str)

    # If hired mid-month, compute proportional worked days
    if hired_date:
        # Reuse the proportional salary helper to get worked calendar days
        _, worked_calendar_days, total_calendar_days = calculate_proportional_salary(
            Decimal("0"),  # Dummy value
            hired_date,
            reference_month,
        )

        # Convert to proportional business days
        # Example: worked 12 of 31 calendar days -> ~10 of 25 business days
        business_days = int(
            (worked_calendar_days / total_calendar_days) * business_days
        )

    # Subtract absences
    worked_days = max(0, business_days - absence_days)

    return worked_days


def calculate_transport_voucher(
    trips_per_day: int,
    fare: Decimal,
    worked_days: int,
) -> Decimal:
    """
    Compute the transport voucher amount from the days actually worked.

    Formula: voucher = trips_per_day x fare x worked_days

    This is the dynamic rule that replaced the fixed monthly amount. The voucher
    is adjusted automatically when there are absences or mid-month hiring.

    Args:
        trips_per_day: number of trips per day (2, 4 or 6)
            - 2: outbound OR return only (special cases)
            - 4: outbound and return, 2 rides each (default)
            - 6: special cases (connections, 3 rides)
        fare: single-ride fare (e.g. R$ 4.60 in Belém)
        worked_days: days the provider actually showed up

    Returns:
        Total voucher amount to be charged

    Raises:
        ValueError: on invalid parameters

    Examples:
        >>> # Full month, 4 trips/day (outbound and return)
        >>> calculate_transport_voucher(4, Decimal('4.60'), 22)
        Decimal('404.80')  # 4 x 4.60 x 22

        >>> # With 1 absence
        >>> calculate_transport_voucher(4, Decimal('4.60'), 21)
        Decimal('386.40')  # 4 x 4.60 x 21

        >>> # Mid-month hiring (11 days)
        >>> calculate_transport_voucher(4, Decimal('4.60'), 11)
        Decimal('202.40')  # 4 x 4.60 x 11
    """
    # Validations
    if trips_per_day <= 0:
        raise InvalidPayrollInputError("trips_per_day must be a positive integer")

    if fare <= 0:
        raise InvalidPayrollInputError("fare must be positive")

    if worked_days < 0:
        raise InvalidPayrollInputError("worked_days cannot be negative")

    # Calculate the voucher
    vt_total = (Decimal(trips_per_day) * fare * Decimal(worked_days)).quantize(
        Decimal("0.01")
    )

    return vt_total


def calculate_transport_voucher_refund(
    trips_per_day: int,
    fare: Decimal,
    absence_days: int,
) -> Decimal:
    """
    Compute the transport voucher refund based on absence days.

    The voucher is treated as a benefit paid separately/in advance. On the payroll
    we only charge back (refund) the amount covering the days NOT worked.

    Formula: refund = trips_per_day x fare x absence_days

    Args:
        trips_per_day: number of trips per day
        fare: single-ride fare
        absence_days: number of days the provider was absent

    Returns:
        Amount to be charged back (refunded) on the payroll
    """
    if absence_days <= 0:
        return Decimal("0.00")

    if trips_per_day <= 0 or fare <= 0:
        return Decimal("0.00")

    refund = (Decimal(trips_per_day) * fare * Decimal(absence_days)).quantize(
        Decimal("0.01")
    )

    return refund


def calculate_hourly_rate(
    monthly_contract_value: Decimal, monthly_hours: int = DEFAULT_MONTHLY_HOURS
) -> Decimal:
    """
    Compute the contractual hourly rate.

    Args:
        monthly_contract_value: monthly amount agreed in the PJ contract
        monthly_hours: reference monthly workload (default 220h)

    Returns:
        Amount per worked hour

    Example:
        >>> calculate_hourly_rate(Decimal('2200'), 220)
        Decimal('10.00')
    """
    if monthly_contract_value <= 0:
        raise InvalidPayrollInputError("Contract value must be greater than zero")
    if monthly_hours <= 0:
        raise InvalidPayrollInputError("Monthly workload must be greater than zero")

    return (monthly_contract_value / Decimal(monthly_hours)).quantize(Decimal("0.01"))


def calculate_advance(
    monthly_contract_value: Decimal,
    percentage: Decimal = DEFAULT_ADVANCE_PERCENTAGE,
) -> Decimal:
    """
    Compute the mid-month advance amount.

    Args:
        monthly_contract_value: monthly contract value
        percentage: advance percentage (default 40%)

    Returns:
        Advance amount

    Example:
        >>> calculate_advance(Decimal('2200'), Decimal('40'))
        Decimal('880.00')
    """
    if percentage < 0 or percentage > 100:
        raise InvalidPayrollInputError("Percentage must be between 0 and 100")

    return ((monthly_contract_value * percentage) / Decimal("100")).quantize(
        Decimal("0.01")
    )


def calculate_balance_after_advance(
    monthly_contract_value: Decimal, advance_value: Decimal
) -> Decimal:
    """
    Compute the balance left to pay after the advance.

    Args:
        monthly_contract_value: monthly contract value
        advance_value: amount already paid as an advance

    Returns:
        Balance for the month's final payment

    Example:
        >>> calculate_balance_after_advance(Decimal('2200'), Decimal('880'))
        Decimal('1320.00')
    """
    return (monthly_contract_value - advance_value).quantize(Decimal("0.01"))


# ==============================================================================
# EARNINGS (AMOUNTS TO RECEIVE)
# ==============================================================================


def calculate_overtime_pay(
    overtime_hours: Decimal,
    hourly_rate: Decimal,
    multiplier: Decimal = DEFAULT_OVERTIME_MULTIPLIER,
) -> Decimal:
    """
    Compute the overtime amount.

    Args:
        overtime_hours: number of overtime hours
        hourly_rate: regular hourly rate
        multiplier: multiplication factor (e.g. 1.5 for +50%, 2.0 for +100%)
    """
    if overtime_hours < 0:
        raise InvalidPayrollInputError("Overtime hours cannot be negative")

    if multiplier < 1:
        # Should multipliers below 1 be allowed? Overtime is usually > 1.
        # Accepted anyway for flexibility.
        pass

    overtime_hourly_rate = hourly_rate * multiplier
    return (overtime_hours * overtime_hourly_rate).quantize(Decimal("0.01"))


def calculate_holiday_pay(
    holiday_hours: Decimal,
    hourly_rate: Decimal,
    multiplier: Decimal = DEFAULT_HOLIDAY_MULTIPLIER,
) -> Decimal:
    """
    Compute the amount for hours worked on holidays.

    Args:
        holiday_hours: number of hours
        hourly_rate: regular hourly rate
        multiplier: multiplication factor (e.g. 2.0 for +100%)
    """
    if holiday_hours < 0:
        raise InvalidPayrollInputError("Holiday hours cannot be negative")

    holiday_hourly_rate = hourly_rate * multiplier
    return (holiday_hours * holiday_hourly_rate).quantize(Decimal("0.01"))


def calculate_night_shift_premium(
    night_hours: Decimal,
    hourly_rate: Decimal,
    multiplier: Decimal = DEFAULT_NIGHT_SHIFT_MULTIPLIER,
) -> Decimal:
    """
    Compute the night-shift premium.

    Args:
        night_hours: number of hours
        hourly_rate: regular hourly rate
        multiplier: multiplication factor (e.g. 1.2 for +20%)
    """
    if night_hours < 0:
        raise InvalidPayrollInputError("Night hours cannot be negative")

    night_hourly_rate = hourly_rate * multiplier
    return (night_hours * night_hourly_rate).quantize(Decimal("0.01"))


def calculate_dsr(
    overtime_value: Decimal,
    holiday_value: Decimal,
    business_days: int,
    sundays_and_holidays: int,
) -> Decimal:
    """
    Compute the DSR (Descanso Semanal Remunerado — weekly paid rest) over
    overtime and holiday pay.

    NOTE: DSR is not a legal obligation for PJ contracts; it is handled here as a
    contractual rule.

    Formula: (overtime + holidays) / business days * (sundays + holidays)

    Args:
        overtime_value: total overtime amount in BRL
        holiday_value: total amount for holidays worked, in BRL
        business_days: number of business days in the month
        sundays_and_holidays: number of sundays + holidays in the month

    Returns:
        DSR amount

    Example:
        >>> calculate_dsr(Decimal('220'), Decimal('160'), 25, 6)
        Decimal('91.20')
    """
    if business_days <= 0:
        raise InvalidPayrollInputError("Business days must be greater than zero")

    total_overtime = overtime_value + holiday_value
    if total_overtime == 0:
        return Decimal("0.00")

    dsr_daily = total_overtime / Decimal(business_days)
    dsr_total = dsr_daily * Decimal(sundays_and_holidays)

    return dsr_total.quantize(Decimal("0.01"))


def calculate_total_earnings(
    balance_after_advance: Decimal,
    overtime_value: Decimal,
    holiday_value: Decimal,
    dsr_value: Decimal,
    night_shift_value: Decimal,
) -> Decimal:
    """
    Compute total earnings (amounts to receive).

    Args:
        balance_after_advance: salary balance left after the advance
        overtime_value: total overtime
        holiday_value: total for holidays worked
        dsr_value: total DSR
        night_shift_value: total night-shift premium

    Returns:
        Sum of every earning

    Example:
        >>> calculate_total_earnings(
        ...     Decimal('1320'), Decimal('150'), Decimal('160'),
        ...     Decimal('25'), Decimal('40')
        ... )
        Decimal('1695.00')
    """
    total = (
        balance_after_advance
        + overtime_value
        + holiday_value
        + dsr_value
        + night_shift_value
    )
    return total.quantize(Decimal("0.01"))


# ==============================================================================
# DISCOUNTS (AMOUNTS TO DEDUCT)
# ==============================================================================


def calculate_lateness_discount(late_minutes: int, hourly_rate: Decimal) -> Decimal:
    """
    Compute the lateness discount (proportional, per minute).

    Args:
        late_minutes: total late minutes in the month
        hourly_rate: regular hourly rate

    Returns:
        Amount to deduct for lateness

    Example:
        >>> calculate_lateness_discount(30, Decimal('10'))
        Decimal('5.00')
    """
    if late_minutes < 0:
        raise InvalidPayrollInputError("Late minutes cannot be negative")

    late_hours = Decimal(late_minutes) / Decimal("60")
    return (late_hours * hourly_rate).quantize(Decimal("0.01"))


def calculate_absence_discount(
    absence_hours: Decimal, hourly_rate: Decimal
) -> Decimal:
    """
    Compute the absence discount.

    Args:
        absence_hours: total absence hours
        hourly_rate: regular hourly rate

    Returns:
        Amount to deduct for absences

    Example:
        >>> calculate_absence_discount(Decimal('8'), Decimal('10'))
        Decimal('80.00')
    """
    if absence_hours < 0:
        raise InvalidPayrollInputError("Absence hours cannot be negative")

    return (absence_hours * hourly_rate).quantize(Decimal("0.01"))


def calculate_absence_discount_per_day(
    absence_days: int, monthly_base_value: Decimal
) -> Decimal:
    """
    Compute the absence discount dividing by a FIXED 30 days.

    IMPORTANT: it always divides by 30, whether the month has 28, 30 or 31 days.
    This is the contractual rule defined by the stakeholder.

    Args:
        absence_days: number of absence days
        monthly_base_value: monthly base salary

    Returns:
        Amount to deduct for absences

    Example:
        >>> calculate_absence_discount_per_day(1, Decimal('2200'))
        Decimal('73.33')  # R$ 2200 / 30 (always 30 days)
    """
    if absence_days < 0:
        raise InvalidPayrollInputError("Absence days cannot be negative")

    # ALWAYS 30 days, fixed rule
    value_per_day = monthly_base_value / Decimal("30")
    return (value_per_day * Decimal(absence_days)).quantize(Decimal("0.01"))


# DSR over absences was REMOVED - a CLT concept, not applicable to PJ contracts.
# This system is PJ-only and does not implement CLT labour rules.


def calculate_total_discounts(
    lateness_discount: Decimal,
    absence_discount: Decimal,
    transport_voucher: Decimal,
    manual_discounts: Decimal,
) -> Decimal:
    """
    Compute total discounts.

    IMPORTANT: DSR over absences is NOT applied (a CLT concept; this system is
    PJ-only).

    Args:
        lateness_discount: discount for lateness
        absence_discount: discount for absences
        transport_voucher: transport voucher amount to deduct
        manual_discounts: any other manual discounts

    Returns:
        Sum of every discount

    Example:
        >>> calculate_total_discounts(
        ...     Decimal('5'), Decimal('80'),
        ...     Decimal('202.40'), Decimal('0')
        ... )
        Decimal('287.40')
    """
    total = (
        lateness_discount + absence_discount + transport_voucher + manual_discounts
    )
    return total.quantize(Decimal("0.01"))


# ==============================================================================
# FINAL AMOUNT
# ==============================================================================


def calculate_net_value(
    total_earnings: Decimal, total_discounts: Decimal
) -> Decimal:
    """
    Compute the net amount payable.

    Args:
        total_earnings: sum of every earning
        total_discounts: sum of every discount

    Returns:
        Final net amount (earnings - discounts)

    Example:
        >>> calculate_net_value(Decimal('1695'), Decimal('300.73'))
        Decimal('1394.27')
    """
    return (total_earnings - total_discounts).quantize(Decimal("0.01"))


# ==============================================================================
# VALIDATION
# ==============================================================================


class PayrollInput(TypedDict, total=False):
    """The values `validate_input_data` checks; every key is optional."""

    monthly_contract_value: Decimal
    overtime_hours: Decimal
    holiday_hours: Decimal
    night_hours: Decimal
    absence_hours: Decimal
    late_minutes: int
    advance_percentage: Decimal
    advance_value: Decimal


class InputValidation(TypedDict):
    """Result of `validate_input_data`."""

    valid: bool
    errors: list[str]


def validate_input_data(data: PayrollInput) -> InputValidation:
    """
    Validate the input data for a payroll calculation.

    Args:
        data: dictionary holding every input value

    Returns:
        Dict with 'valid' (bool) and 'errors' (list)

    Example:
        >>> validate_input_data({
        ...     'monthly_contract_value': Decimal('2200'),
        ...     'overtime_hours': Decimal('10'),
        ...     'late_minutes': 30
        ... })
        {'valid': True, 'errors': []}
    """
    errors: list[str] = []

    # Monetary values
    if data.get("monthly_contract_value", 0) <= 0:
        errors.append("Contract value must be greater than zero")

    # Hours
    if data.get("overtime_hours", 0) < 0:
        errors.append("Overtime hours cannot be negative")
    if data.get("holiday_hours", 0) < 0:
        errors.append("Holiday hours cannot be negative")
    if data.get("night_hours", 0) < 0:
        errors.append("Night hours cannot be negative")
    if data.get("absence_hours", 0) < 0:
        errors.append("Absence hours cannot be negative")

    # Minutes
    if data.get("late_minutes", 0) < 0:
        errors.append("Late minutes cannot be negative")

    # Percentages
    advance_percentage = data.get("advance_percentage", 40)
    if advance_percentage < 0 or advance_percentage > 100:
        errors.append("Advance percentage must be between 0 and 100")

    # Advance vs salary
    if data.get("advance_value", 0) > data.get("monthly_contract_value", 0):
        errors.append("Advance cannot be greater than the contract value")

    return {"valid": len(errors) == 0, "errors": errors}


# ==============================================================================
# MAIN ENTRY POINT (COMPUTES EVERYTHING)
# ==============================================================================


def calculate_full_payroll(
    monthly_contract_value: Decimal,
    advance_percentage: Decimal = DEFAULT_ADVANCE_PERCENTAGE,
    overtime_hours: Decimal = Decimal("0"),
    holiday_hours: Decimal = Decimal("0"),
    night_hours: Decimal = Decimal("0"),
    late_minutes: int = 0,
    absence_hours: Decimal = Decimal("0"),
    transport_voucher: Decimal = Decimal("0"),
    manual_discounts: Decimal = Decimal("0"),
    monthly_hours: int = DEFAULT_MONTHLY_HOURS,
    month_business_days: int = 22,
    month_sundays_and_holidays: int = 8,
    # Configuration parameters (defaults kept for compatibility)
    overtime_multiplier: Decimal = DEFAULT_OVERTIME_MULTIPLIER,
    holiday_multiplier: Decimal = DEFAULT_HOLIDAY_MULTIPLIER,
    night_shift_multiplier: Decimal = DEFAULT_NIGHT_SHIFT_MULTIPLIER,
    absence_days: int = 0,  # Enables the correct 1/30 absence rule
) -> Dict[str, Decimal]:
    """
    Compute every payroll amount for a PJ contract in one call, honouring the
    company's configuration.
    """
    # Validate input
    validation = validate_input_data(
        {
            "monthly_contract_value": monthly_contract_value,
            "overtime_hours": overtime_hours,
            "holiday_hours": holiday_hours,
            "night_hours": night_hours,
            "late_minutes": late_minutes,
            "absence_hours": absence_hours,
            "advance_percentage": advance_percentage,
            "advance_value": calculate_advance(
                monthly_contract_value, advance_percentage
            ),
        }
    )

    if not validation["valid"]:
        raise InvalidPayrollInputError(f"Invalid data: {', '.join(validation['errors'])}")

    # Base calculations
    hourly_rate = calculate_hourly_rate(monthly_contract_value, monthly_hours)
    advance = calculate_advance(monthly_contract_value, advance_percentage)
    balance = calculate_balance_after_advance(monthly_contract_value, advance)

    # Earnings
    overtime_value = calculate_overtime_pay(
        overtime_hours, hourly_rate, overtime_multiplier
    )
    holiday_value = calculate_holiday_pay(
        holiday_hours, hourly_rate, holiday_multiplier
    )
    night_shift_value = calculate_night_shift_premium(
        night_hours, hourly_rate, night_shift_multiplier
    )
    dsr_value = calculate_dsr(
        overtime_value, holiday_value, month_business_days, month_sundays_and_holidays
    )

    total_earnings = calculate_total_earnings(
        balance, overtime_value, holiday_value, dsr_value, night_shift_value
    )

    # Discounts (NO DSR over absences - that is a CLT concept)
    lateness_discount = calculate_lateness_discount(late_minutes, hourly_rate)

    # Absence calculation: prefer absence_days (the 1/30 rule), fall back to hours
    if absence_days > 0:
        absence_discount = calculate_absence_discount_per_day(
            absence_days, monthly_contract_value
        )
    else:
        # Fallback / compatibility
        absence_discount = calculate_absence_discount(absence_hours, hourly_rate)

    total_discounts_calc = calculate_total_discounts(
        lateness_discount, absence_discount, transport_voucher, manual_discounts
    )

    # Final amount
    net_value = calculate_net_value(total_earnings, total_discounts_calc)

    return {
        # Base
        "hourly_rate": hourly_rate,
        "advance": advance,
        "balance_after_advance": balance,
        # Earnings
        "overtime_pay": overtime_value,
        "holiday_pay": holiday_value,
        "night_shift_premium": night_shift_value,
        "dsr": dsr_value,
        "total_earnings": total_earnings,
        # Discounts
        "lateness_discount": lateness_discount,
        "absence_discount": absence_discount,
        # 'dsr_over_absences': REMOVED - a CLT concept
        "transport_voucher": transport_voucher,
        "manual_discounts": manual_discounts,
        "total_discounts": total_discounts_calc,
        # Final
        "gross_value": total_earnings,
        "net_value": net_value,
    }
