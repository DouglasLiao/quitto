"""
Payroll service for PJ (Brazilian service provider) contracts.

This module holds the application logic that creates and manages payrolls,
orchestrating the Django models and the domain calculation functions.

Following the Django-Styleguide:
- Services own every write-side business rule
- Model.save() only persists data - no calculations
- Every calculation rule is centralised here
"""

import calendar
import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

from django.db import transaction
from django.utils import timezone
from workalendar.america import Brazil

from site_manage.application.queries.selectors import math_template_get_default
from site_manage.domain.payroll_calculator import (
    DEFAULT_HOLIDAY_MULTIPLIER,
    DEFAULT_NIGHT_SHIFT_MULTIPLIER,
    DEFAULT_OVERTIME_MULTIPLIER,
)
from site_manage.infrastructure.models import (
    ItemType,
    Payroll,
    PayrollConfiguration,
    PayrollItem,
    PayrollStatus,
    Provider,
)

logger = logging.getLogger(__name__)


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

    Example:
        >>> calculate_month_days('2026-01')
        (25, 6)  # 25 business days, 6 sundays+holidays
        >>> calculate_month_days('01/2026')
        (25, 6)  # same result
    """
    # Detect the format and split into year and month
    if "/" in reference_month:
        # MM/YYYY format
        month, year = map(int, reference_month.split("/"))
    else:
        # YYYY-MM format
        year, month = map(int, reference_month.split("-"))

    cal = Brazil()

    # Total days in the month
    _, num_days = calendar.monthrange(year, month)

    # Count business days (workalendar already knows the Brazilian holidays)
    business_days = 0
    sundays = 0
    holidays = 0

    for day in range(1, num_days + 1):
        date = datetime(year, month, day).date()

        # Is it a sunday?
        if date.weekday() == 6:  # 6 = sunday
            sundays += 1
        # Is it a holiday (and not a sunday)?
        elif cal.is_holiday(date):
            holidays += 1
        # Neither sunday nor holiday: a business day
        else:
            business_days += 1

    sundays_and_holidays = sundays + holidays

    return business_days, sundays_and_holidays


def _calculate_payroll_values(payroll: Payroll) -> dict:
    """
    Internal helper that runs every calculation for a payroll.

    Centralises the logic that used to live in Payroll.save(). Returns a dict of
    every computed field, to be assigned onto the Payroll object before saving.

    Args:
        payroll: a Payroll instance with the input fields filled in

    Returns:
        Dict holding every computed field
    """
    from site_manage.domain.payroll_calculator import (
        calculate_full_payroll,
        calculate_proportional_salary,
        calculate_transport_voucher,
        calculate_worked_days,
        reference_month_to_date,
    )

    result = {}

    # -- Chronological ordering key (T-06) -------------------------------------
    # Derived here, in a single place, so that creation and recalculation can
    # never drift apart from `reference_month`.
    result["reference_date"] = reference_month_to_date(payroll.reference_month)

    # -- Proportional salary ---------------------------------------------------
    if payroll.hired_date:
        proportional_value, worked_days, _ = calculate_proportional_salary(
            payroll.provider.monthly_value, payroll.hired_date, payroll.reference_month
        )
        result["proportional_base_value"] = proportional_value
        result["worked_days"] = worked_days
        result["base_value"] = proportional_value
    else:
        result["worked_days"] = 0
        result["proportional_base_value"] = Decimal("0.00")

    base_value = result.get("base_value", payroll.base_value)

    # -- Transport voucher -----------------------------------------------------
    if payroll.provider.vt_enabled:
        effective_days = calculate_worked_days(
            reference_month=payroll.reference_month,
            absence_days=payroll.absence_days,
            hired_date=payroll.hired_date,
        )
        result["vt_value"] = calculate_transport_voucher(
            trips_per_day=payroll.provider.vt_trips_per_day,
            fare=payroll.provider.vt_fare,
            worked_days=effective_days,
        )
    else:
        result["vt_value"] = Decimal("0.00")

    # -- Business days / holidays ----------------------------------------------
    business_days, sundays_and_holidays = calculate_month_days(
        payroll.reference_month
    )

    # -- Company configuration -------------------------------------------------
    calc_kwargs = {}
    try:
        config = payroll.provider.company.payroll_config
        calc_kwargs["overtime_multiplier"] = Decimal("1") + (
            config.overtime_percentage / Decimal("100")
        )
        calc_kwargs["holiday_multiplier"] = Decimal("1") + (
            config.holiday_percentage / Decimal("100")
        )
        calc_kwargs["night_shift_multiplier"] = Decimal("1") + (
            config.night_shift_percentage / Decimal("100")
        )
    except PayrollConfiguration.DoesNotExist:
        # The company has no configuration of its own, so fall back to the
        # system default template. T-07: this path only READS. It used to create
        # the template when it was missing, which made a payroll calculation
        # write global configuration as a side effect.
        #
        # The template is guaranteed to exist by the data migration
        # `0006_default_payroll_math_template`. If it is still missing (a
        # hand-edited database), we fall back to the domain constants, which are
        # numerically identical to the default template (1.5 / 2.0 / 1.2).
        default_template = math_template_get_default()

        if default_template is not None:
            calc_kwargs["overtime_multiplier"] = Decimal("1") + (
                default_template.overtime_percentage / Decimal("100")
            )
            calc_kwargs["holiday_multiplier"] = Decimal("1") + (
                default_template.holiday_percentage / Decimal("100")
            )
            calc_kwargs["night_shift_multiplier"] = Decimal("1") + (
                default_template.night_shift_percentage / Decimal("100")
            )
        else:
            logger.warning(
                "No default PayrollMathTemplate found; falling back to the "
                "domain default constants for the %s payroll.",
                payroll.reference_month,
            )
            calc_kwargs["overtime_multiplier"] = DEFAULT_OVERTIME_MULTIPLIER
            calc_kwargs["holiday_multiplier"] = DEFAULT_HOLIDAY_MULTIPLIER
            calc_kwargs["night_shift_multiplier"] = DEFAULT_NIGHT_SHIFT_MULTIPLIER

    from site_manage.domain.payroll_calculator import (
        calculate_transport_voucher_refund,
    )

    # -- Main calculation ------------------------------------------------------
    # The voucher is now computed as a REFUND of the absence days (when any)
    if payroll.absence_days > 0 and payroll.provider.vt_enabled:
        vt_for_calculation = calculate_transport_voucher_refund(
            trips_per_day=payroll.provider.vt_trips_per_day,
            fare=payroll.provider.vt_fare,
            absence_days=payroll.absence_days,
        )
    elif payroll.vt_discount > 0 and not payroll.provider.vt_enabled:
        # Keep compatibility with a legacy/fixed manual amount
        vt_for_calculation = payroll.vt_discount
    else:
        vt_for_calculation = Decimal("0.00")

    # Store the computed amount on the object for reference
    result["vt_value"] = vt_for_calculation

    advance_value = payroll.advance_value
    advance_percentage = (
        (advance_value / base_value * 100) if base_value > 0 else Decimal("0")
    )

    calculated = calculate_full_payroll(
        monthly_contract_value=base_value,
        advance_percentage=advance_percentage,
        overtime_hours=payroll.overtime_hours_50,
        holiday_hours=payroll.holiday_hours,
        night_hours=payroll.night_hours,
        late_minutes=payroll.late_minutes,
        absence_hours=payroll.absence_hours,
        transport_voucher=vt_for_calculation,
        manual_discounts=payroll.manual_discounts,
        monthly_hours=(
            payroll.provider.monthly_hours if payroll.provider_id else 220
        ),
        month_business_days=business_days,
        month_sundays_and_holidays=sundays_and_holidays,
        absence_days=payroll.absence_days,  # Enables the 1/30 rule
        **calc_kwargs,
    )

    # -- Map the result onto model fields --------------------------------------
    result.update(
        {
            "hourly_rate": calculated["hourly_rate"],
            "remaining_value": calculated["balance_after_advance"],
            "overtime_amount": calculated["overtime_pay"],
            "holiday_amount": calculated["holiday_pay"],
            "night_shift_amount": calculated["night_shift_premium"],
            "dsr_amount": calculated["dsr"],
            "total_earnings": calculated["total_earnings"],
            "late_discount": calculated["lateness_discount"],
            "absence_discount": calculated["absence_discount"],
            "total_discounts": calculated["total_discounts"],
            "gross_value": calculated["gross_value"],
            "net_value": calculated["net_value"],
        }
    )

    return result


def _apply_calculated_values(payroll: Payroll, values: dict) -> None:
    """Assign the computed values onto the Payroll object."""
    for field, value in values.items():
        setattr(payroll, field, value)


class PayrollService:
    """
    Service that manages PJ payrolls.

    Orchestrates creation, updates and the payroll lifecycle, wiring the Django
    models to the domain calculation rules.

    Following the Django-Styleguide: every business rule lives here, not in
    Model.save().
    """

    @transaction.atomic
    def create_payroll(
        self,
        provider_id: int,
        reference_month: str,
        overtime_hours_50: Decimal = Decimal("0"),
        holiday_hours: Decimal = Decimal("0"),
        night_hours: Decimal = Decimal("0"),
        late_minutes: int = 0,
        absence_days: int = 0,
        absence_hours: Decimal = Decimal("0"),
        manual_discounts: Decimal = Decimal("0"),
        advance_already_paid: Optional[Decimal] = None,
        hired_date=None,
        notes: str = None,
    ) -> Payroll:
        """
        Create a new payroll for a PJ provider.

        Runs every calculation before persisting.

        Args:
            provider_id: provider ID
            reference_month: reference month (MM/YYYY)
            overtime_hours_50: overtime hours at +50%
            holiday_hours: hours worked on holidays
            night_hours: hours eligible for the night-shift premium
            late_minutes: late minutes
            absence_days: absence days
            absence_hours: absence hours (deprecated - use absence_days)
            manual_discounts: manual discounts
            advance_already_paid: advance already paid (when None, computed
                automatically)
            hired_date: hiring date (drives the proportional salary)
            notes: free-form notes

        Returns:
            The created Payroll instance, with every amount computed

        Raises:
            Provider.DoesNotExist: when the provider does not exist
            ValueError: when the input data is invalid
        """
        provider = Provider.objects.select_related("company__payroll_config").get(
            pk=provider_id
        )

        # Reject duplicates
        if Payroll.objects.filter(
            provider=provider, reference_month=reference_month
        ).exists():
            raise ValueError(
                f"A payroll already exists for {provider.name} in {reference_month}"
            )

        # Compute the advance
        if advance_already_paid is None:
            if provider.advance_enabled:
                advance_already_paid = (
                    provider.monthly_value
                    * provider.advance_percentage
                    / Decimal("100")
                ).quantize(Decimal("0.01"))
            else:
                advance_already_paid = Decimal("0.00")

        if advance_already_paid > provider.monthly_value:
            raise ValueError(
                f"The advance (R$ {advance_already_paid}) cannot be greater than "
                f"the monthly value (R$ {provider.monthly_value})"
            )

        # Build the object without saving it
        payroll = Payroll(
            provider=provider,
            reference_month=reference_month,
            base_value=provider.monthly_value,
            advance_value=advance_already_paid,
            overtime_hours_50=overtime_hours_50,
            holiday_hours=holiday_hours,
            night_hours=night_hours,
            late_minutes=late_minutes,
            absence_days=absence_days,
            absence_hours=absence_hours,
            manual_discounts=manual_discounts,
            vt_discount=provider.vt_fare,  # deprecated field - kept for compatibility
            hired_date=hired_date,
            notes=notes,
        )

        # Run every calculation and assign the results onto the object
        values = _calculate_payroll_values(payroll)
        _apply_calculated_values(payroll, values)

        # Persist
        payroll.save()

        # Create the itemised breakdown
        self._create_payroll_items(payroll)

        return payroll

    def _create_payroll_items(self, payroll: Payroll) -> None:
        """
        Create the payroll's itemised breakdown, for transparency.

        Args:
            payroll: the payroll instance
        """
        items = []

        # === CREDITS (EARNINGS) ===

        items.append(
            PayrollItem(
                payroll=payroll,
                type=ItemType.CREDIT,
                description="Base salary (after the advance)",
                amount=payroll.remaining_value,
            )
        )

        if payroll.overtime_amount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.CREDIT,
                    description=f"Overtime +50% ({payroll.overtime_hours_50}h)",
                    amount=payroll.overtime_amount,
                )
            )

        if payroll.holiday_amount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.CREDIT,
                    description=f"Holidays worked ({payroll.holiday_hours}h)",
                    amount=payroll.holiday_amount,
                )
            )

        if payroll.night_shift_amount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.CREDIT,
                    description=f"Night-shift premium ({payroll.night_hours}h)",
                    amount=payroll.night_shift_amount,
                )
            )

        if payroll.dsr_amount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.CREDIT,
                    description="DSR over overtime",
                    amount=payroll.dsr_amount,
                )
            )

        # === DEBITS (DISCOUNTS) ===

        if payroll.advance_value > 0:
            percentage = (payroll.advance_value / payroll.base_value * 100).quantize(
                Decimal("0.01")
            )
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description=f"Mid-month advance ({percentage}%)",
                    amount=payroll.advance_value,
                )
            )

        if payroll.late_discount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description=f"Lateness ({payroll.late_minutes} minutes)",
                    amount=payroll.late_discount,
                )
            )

        if payroll.absence_discount > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description=f"Absences ({payroll.absence_days} days)",
                    amount=payroll.absence_discount,
                )
            )

        if payroll.vt_value > 0:
            # Spell out the refund when there were absences
            vt_description = "Transport voucher"
            if payroll.absence_days > 0:
                vt_description = (
                    f"Unused transport voucher refund ({payroll.absence_days} days)"
                )

            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description=vt_description,
                    amount=payroll.vt_value,
                )
            )
        elif payroll.vt_discount > 0:
            # Compatibility with the deprecated field
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description="Transport voucher (manual)",
                    amount=payroll.vt_discount,
                )
            )

        if payroll.manual_discounts > 0:
            items.append(
                PayrollItem(
                    payroll=payroll,
                    type=ItemType.DEBIT,
                    description="Other discounts",
                    amount=payroll.manual_discounts,
                )
            )

        PayrollItem.objects.bulk_create(items)

    @transaction.atomic
    def close_payroll(self, payroll_id: int) -> Payroll:
        """
        Close the payroll (DRAFT -> CLOSED).

        Args:
            payroll_id: ID of the payroll to close

        Returns:
            The updated payroll

        Raises:
            Payroll.DoesNotExist: when the payroll does not exist
            ValueError: when the payroll is already closed or paid
        """
        payroll = Payroll.objects.get(pk=payroll_id)

        if payroll.status != PayrollStatus.DRAFT:
            raise ValueError(
                f"The payroll is already in status "
                f"'{payroll.get_status_display()}'. Only draft payrolls can be "
                f"closed."
            )

        payroll.status = PayrollStatus.CLOSED
        payroll.closed_at = timezone.now()
        payroll.save()

        return payroll

    @transaction.atomic
    def mark_as_paid(self, payroll_id: int) -> Payroll:
        """
        Mark the payroll as paid (CLOSED -> PAID).

        Args:
            payroll_id: payroll ID

        Returns:
            The updated payroll

        Raises:
            Payroll.DoesNotExist: when the payroll does not exist
            ValueError: when the payroll is not closed
        """
        payroll = Payroll.objects.get(pk=payroll_id)

        if payroll.status == PayrollStatus.PAID:
            raise ValueError("The payroll is already marked as paid")

        if payroll.status != PayrollStatus.CLOSED:
            raise ValueError(
                f"The payroll must be closed before it can be marked as paid. "
                f"Current status: '{payroll.get_status_display()}'"
            )

        payroll.status = PayrollStatus.PAID
        payroll.paid_at = timezone.now()
        payroll.save()

        return payroll

    @transaction.atomic
    def reopen_payroll(self, payroll_id: int) -> Payroll:
        """
        Reopen a closed payroll (CLOSED -> DRAFT).

        Args:
            payroll_id: payroll ID

        Returns:
            The reopened payroll

        Raises:
            ValueError: when the payroll is already paid or already a draft
        """
        payroll = Payroll.objects.get(pk=payroll_id)

        if payroll.status == PayrollStatus.PAID:
            raise ValueError("Paid payrolls cannot be reopened")

        if payroll.status == PayrollStatus.DRAFT:
            raise ValueError("The payroll is already a draft")

        payroll.status = PayrollStatus.DRAFT
        payroll.closed_at = None
        payroll.save()

        return payroll

    @transaction.atomic
    def recalculate_payroll(
        self, payroll_id: int, sync_provider_data: bool = False, **updates
    ) -> Payroll:
        """
        Recalculate the payroll with new values (only while it is a DRAFT).

        Args:
            payroll_id: payroll ID
            sync_provider_data: when True, refresh the base data (salary,
                transport voucher) from the provider
            **updates: fields to update (e.g. overtime_hours_50=10)

        Returns:
            The recalculated payroll

        Raises:
            Payroll.DoesNotExist: when the payroll does not exist
            ValueError: when the payroll is not a draft
        """
        payroll = (
            Payroll.objects.select_for_update()
            .select_related("provider__company")
            .get(pk=payroll_id)
        )

        if payroll.status != PayrollStatus.DRAFT:
            raise ValueError(
                f"Only draft payrolls can be edited. "
                f"Current status: '{payroll.get_status_display()}'"
            )

        allowed_fields = [
            "overtime_hours_50",
            "holiday_hours",
            "night_hours",
            "late_minutes",
            "absence_days",
            "absence_hours",
            "manual_discounts",
            "vt_discount",
            "notes",
            "provider_id",
            "hired_date",
        ]

        if sync_provider_data:
            # Refresh the base data from the provider
            provider = payroll.provider
            payroll.base_value = provider.monthly_value

            # Recompute the advance when it is enabled
            if provider.advance_enabled:
                payroll.advance_value = (
                    provider.monthly_value
                    * provider.advance_percentage
                    / Decimal("100")
                ).quantize(Decimal("0.01"))
            else:
                payroll.advance_value = Decimal("0.00")

            # Refresh the voucher defaults (a full refresh is assumed here).
            # The voucher itself is computed dynamically in
            # _calculate_payroll_values, straight from the provider; the
            # vt_discount field is legacy, but we keep it in sync when used.
            payroll.vt_discount = provider.vt_fare

        for field, value in updates.items():
            if field not in allowed_fields:
                raise ValueError(f"Field '{field}' cannot be updated")

            if field == "provider_id":
                # Reject a provider that already has a payroll this month
                # (other than this very one)
                if (
                    Payroll.objects.filter(
                        provider_id=value, reference_month=payroll.reference_month
                    )
                    .exclude(pk=payroll.id)
                    .exists()
                ):
                    raise ValueError(
                        f"The selected provider already has a payroll for "
                        f"{payroll.reference_month}"
                    )

                new_provider = Provider.objects.select_related(
                    "company__payroll_config"
                ).get(pk=value)

                # The new provider must belong to the same company
                if new_provider.company_id != payroll.provider.company_id:
                    raise ValueError(
                        "The new provider must belong to the same company."
                    )

                payroll.provider = new_provider
                payroll.base_value = new_provider.monthly_value
                if new_provider.advance_enabled:
                    payroll.advance_value = (
                        new_provider.monthly_value
                        * new_provider.advance_percentage
                        / Decimal("100")
                    ).quantize(Decimal("0.01"))
                else:
                    payroll.advance_value = Decimal("0.00")
                continue

            setattr(payroll, field, value)

        # Recalculate and apply
        values = _calculate_payroll_values(payroll)
        _apply_calculated_values(payroll, values)

        payroll.save()

        # Rebuild the itemised breakdown
        PayrollItem.objects.filter(payroll=payroll).delete()
        self._create_payroll_items(payroll)

        return payroll

    def get_payroll_details(self, payroll_id: int) -> Dict:
        """
        Return the payroll in full, including the itemised breakdown.

        Args:
            payroll_id: payroll ID

        Returns:
            Dict holding every payroll field and its items

        Raises:
            Payroll.DoesNotExist: when the payroll does not exist
        """
        payroll = Payroll.objects.select_related("provider").get(pk=payroll_id)
        items = PayrollItem.objects.filter(payroll=payroll).order_by(
            "type", "description"
        )

        return {
            "id": payroll.id,
            "provider": {
                "id": payroll.provider.id,
                "name": payroll.provider.name,
                "role": payroll.provider.role,
            },
            "reference_month": payroll.reference_month,
            "status": payroll.status,
            "base_value": payroll.base_value,
            "hourly_rate": payroll.hourly_rate,
            "advance_value": payroll.advance_value,
            "remaining_value": payroll.remaining_value,
            "hours": {
                "overtime_50": payroll.overtime_hours_50,
                "holiday": payroll.holiday_hours,
                "night": payroll.night_hours,
                "late_minutes": payroll.late_minutes,
                "absence": payroll.absence_hours,
            },
            "earnings": {
                "overtime": payroll.overtime_amount,
                "holiday": payroll.holiday_amount,
                "night_shift": payroll.night_shift_amount,
                "dsr": payroll.dsr_amount,
                "total": payroll.total_earnings,
            },
            "discounts": {
                "late": payroll.late_discount,
                "absence": payroll.absence_discount,
                "vt": payroll.vt_value or payroll.vt_discount,
                "manual": payroll.manual_discounts,
                "total": payroll.total_discounts,
            },
            "gross_value": payroll.gross_value,
            "net_value": payroll.net_value,
            "items": [
                {
                    "type": item.type,
                    "description": item.description,
                    "amount": item.amount,
                }
                for item in items
            ],
            "notes": payroll.notes,
            "closed_at": payroll.closed_at,
            "paid_at": payroll.paid_at,
            "created_at": payroll.created_at,
            "updated_at": payroll.updated_at,
        }
