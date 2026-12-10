"""
Payroll service for PJ (Brazilian service provider) contracts.

This module holds the application logic that creates and manages payrolls,
orchestrating the Django models and the domain calculation functions.

- A `PayrollService` is bound to ONE company (`PayrollService(company=...)`).
  Every lookup goes through that scope, so a command can never touch another
  tenant's payroll or provider, whoever calls it (view, seeder, integration).
- Writes lock the row they check (`select_for_update`) inside the same
  transaction, so the status check and the write see the same data.
- The lifecycle rules live in `site_manage.domain.payroll_status`; rule
  violations raise `site_manage.domain.exceptions` (mapped to HTTP centrally).
- Model.save() only persists data - no calculations.
"""

import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from site_manage.application.queries.selectors import math_template_get_default
from site_manage.domain import payroll_status
from site_manage.domain.exceptions import (
    InvalidPayrollInputError,
    PayrollAlreadyExistsError,
    PayrollNotFoundError,
    ProviderNotFoundError,
)
from site_manage.domain.payroll_calculator import (
    DEFAULT_HOLIDAY_MULTIPLIER,
    DEFAULT_NIGHT_SHIFT_MULTIPLIER,
    DEFAULT_OVERTIME_MULTIPLIER,
    calculate_full_payroll,
    calculate_month_days,
    calculate_proportional_salary,
    calculate_transport_voucher_refund,
    reference_month_to_date,
)
from site_manage.infrastructure.models import (
    ItemType,
    Payroll,
    PayrollConfiguration,
    PayrollItem,
    Provider,
)

logger = logging.getLogger(__name__)

# Fields `recalculate_payroll` accepts.
EDITABLE_FIELDS = frozenset(
    {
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
    }
)


def _percentage_to_multiplier(percentage: Decimal) -> Decimal:
    return Decimal("1") + (percentage / Decimal("100"))


def _resolve_multipliers(company) -> dict:
    """
    The overtime / holiday / night-shift multipliers for a company.

    Precedence: the company's configuration, then the system default template,
    then the domain constants. T-07: this only READS - it never creates the
    template. The template is guaranteed by the data migration
    `0006_default_payroll_math_template`; the constants (numerically identical:
    1.5 / 2.0 / 1.2) only cover a hand-edited database.
    """
    try:
        source = company.payroll_config
    except PayrollConfiguration.DoesNotExist:
        source = math_template_get_default()

    if source is None:
        logger.warning(
            "No default PayrollMathTemplate found; using the domain constants "
            "(company id %s).",
            company.pk,
        )
        return {
            "overtime_multiplier": DEFAULT_OVERTIME_MULTIPLIER,
            "holiday_multiplier": DEFAULT_HOLIDAY_MULTIPLIER,
            "night_shift_multiplier": DEFAULT_NIGHT_SHIFT_MULTIPLIER,
        }
    return {
        "overtime_multiplier": _percentage_to_multiplier(source.overtime_percentage),
        "holiday_multiplier": _percentage_to_multiplier(source.holiday_percentage),
        "night_shift_multiplier": _percentage_to_multiplier(
            source.night_shift_percentage
        ),
    }


def _default_advance(provider: Provider) -> Decimal:
    """The provider's mid-month advance, from its percentage (0 when disabled)."""
    if not provider.advance_enabled:
        return Decimal("0.00")
    return (
        provider.monthly_value * provider.advance_percentage / Decimal("100")
    ).quantize(Decimal("0.01"))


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

    # -- Business days / holidays ----------------------------------------------
    business_days, sundays_and_holidays = calculate_month_days(
        payroll.reference_month
    )

    # -- Company configuration -------------------------------------------------
    calc_kwargs = _resolve_multipliers(payroll.provider.company)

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
    Creates payrolls and drives their lifecycle, for ONE company.

    Args:
        company: the tenant (`users.Company`). Required: there is no unscoped
            service. The API passes `request.user.company`; the seeder passes
            the company it is seeding.
    """

    def __init__(self, *, company):
        if company is None:
            raise TypeError("PayrollService needs the company it acts for")
        self.company = company

    # ── Scoped lookups ────────────────────────────────────────────────────

    def _payrolls(self):
        return Payroll.objects.filter(provider__company=self.company)

    def _lock_payroll(self, payroll_id) -> Payroll:
        """The company's payroll, row-locked for the current transaction."""
        payroll = (
            self._payrolls()
            .select_for_update()
            .select_related("provider__company")
            .filter(pk=payroll_id)
            .first()
        )
        if payroll is None:
            raise PayrollNotFoundError(f"payroll {payroll_id}")
        return payroll

    def _provider(self, provider_id) -> Provider:
        provider = (
            Provider.objects.select_related("company__payroll_config")
            .filter(pk=provider_id, company=self.company)
            .first()
        )
        if provider is None:
            raise ProviderNotFoundError(f"provider {provider_id}")
        return provider

    # ── Creation ──────────────────────────────────────────────────────────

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
        Create and calculate a payroll for one of the company's providers.

        Args:
            advance_already_paid: when None, derived from the provider's
                advance percentage.
            hired_date: drives the proportional salary.
            (the others are the payroll's input fields)

        Raises:
            ProviderNotFoundError: the provider is not the company's.
            PayrollAlreadyExistsError: the month already has a payroll.
            InvalidPayrollInputError: inconsistent input values.
        """
        provider = self._provider(provider_id)

        if Payroll.objects.filter(
            provider=provider, reference_month=reference_month
        ).exists():
            raise PayrollAlreadyExistsError(f"provider {provider.pk}, {reference_month}")

        if advance_already_paid is None:
            advance_already_paid = _default_advance(provider)
        if advance_already_paid > provider.monthly_value:
            raise InvalidPayrollInputError("the advance exceeds the monthly value")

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
        _apply_calculated_values(payroll, _calculate_payroll_values(payroll))

        try:
            # A savepoint, so a lost race on the unique key leaves the outer
            # transaction usable.
            with transaction.atomic():
                payroll.save()
        except IntegrityError as exc:
            # Two concurrent requests passed the `exists()` check; the
            # unique key (provider, reference_month) decided.
            raise PayrollAlreadyExistsError(
                f"provider {provider.pk}, {reference_month}"
            ) from exc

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

    # ── Lifecycle ─────────────────────────────────────────────────────────

    def _transition(self, payroll_id, action: str) -> Payroll:
        if settings.PAYROLL_LIFECYCLE_EVENT_SOURCED:
            # With the flag on, the event stream is the source of truth and
            # this column is its projection (ADR 0018). Changing it here would
            # make the two disagree.
            raise RuntimeError(
                "payroll transitions go through payroll_lifecycle while "
                "PAYROLL_LIFECYCLE_EVENT_SOURCED is on"
            )
        payroll = self._lock_payroll(payroll_id)
        payroll.status = payroll_status.next_status(payroll.status, action)
        now = timezone.now()
        if action == "close":
            payroll.closed_at = now
        elif action == "mark_paid":
            payroll.paid_at = now
        elif action == "reopen":
            payroll.closed_at = None
        payroll.save()
        return payroll

    @transaction.atomic
    def close_payroll(self, payroll_id: int) -> Payroll:
        """DRAFT -> CLOSED. Raises PayrollTransitionError otherwise."""
        return self._transition(payroll_id, "close")

    @transaction.atomic
    def mark_as_paid(self, payroll_id: int) -> Payroll:
        """CLOSED -> PAID. Raises PayrollTransitionError otherwise."""
        return self._transition(payroll_id, "mark_paid")

    @transaction.atomic
    def reopen_payroll(self, payroll_id: int) -> Payroll:
        """CLOSED -> DRAFT. Raises PayrollTransitionError otherwise."""
        return self._transition(payroll_id, "reopen")

    @transaction.atomic
    def apply_lifecycle_projection(
        self,
        payroll_id: int,
        *,
        status: str,
        closed_at: datetime | None,
        paid_at: datetime | None,
    ) -> None:
        """
        Write the lifecycle columns as projected from the payroll's event
        stream (ADR 0018). No transition rule is checked here: the aggregate
        in `payroll_lifecycle` already decided, and the projection only copies.
        """
        payroll = self._lock_payroll(payroll_id)
        payroll.status = status
        payroll.closed_at = closed_at
        payroll.paid_at = paid_at
        payroll.save(update_fields=["status", "closed_at", "paid_at", "updated_at"])

    @transaction.atomic
    def delete_payroll(self, payroll_id: int) -> None:
        """
        Delete a draft. A closed or paid payroll is a record of what was (or
        will be) paid, so it stays.

        Raises:
            PayrollNotFoundError, PayrollNotDeletableError.
        """
        payroll = self._lock_payroll(payroll_id)
        payroll_status.ensure_deletable(payroll.status)
        payroll.delete()

    @transaction.atomic
    def recalculate_payroll(
        self, payroll_id: int, sync_provider_data: bool = False, **updates
    ) -> Payroll:
        """
        Apply new input values to a draft and recalculate it.

        Args:
            sync_provider_data: refresh salary, advance and voucher from the
                provider before recalculating.
            **updates: fields from `EDITABLE_FIELDS`.

        Raises:
            PayrollNotFoundError: not the company's payroll.
            PayrollNotEditableError: the payroll is not a draft.
            InvalidPayrollInputError: a field that cannot be edited.
            ProviderNotFoundError: `provider_id` is not the company's.
            PayrollAlreadyExistsError: that provider already has the month.
        """
        payroll = self._lock_payroll(payroll_id)
        payroll_status.ensure_editable(payroll.status)

        unknown = set(updates) - EDITABLE_FIELDS
        if unknown:
            raise InvalidPayrollInputError(f"not editable: {sorted(unknown)}")

        if sync_provider_data:
            provider = payroll.provider
            payroll.base_value = provider.monthly_value
            payroll.advance_value = _default_advance(provider)
            # The voucher itself is computed from the provider in
            # _calculate_payroll_values; vt_discount is legacy, kept in sync.
            payroll.vt_discount = provider.vt_fare

        for field, value in updates.items():
            if field == "provider_id":
                self._switch_provider(payroll, value)
            else:
                setattr(payroll, field, value)

        _apply_calculated_values(payroll, _calculate_payroll_values(payroll))
        payroll.save()

        PayrollItem.objects.filter(payroll=payroll).delete()
        self._create_payroll_items(payroll)
        return payroll

    def _switch_provider(self, payroll: Payroll, provider_id) -> None:
        if (
            Payroll.objects.filter(
                provider_id=provider_id, reference_month=payroll.reference_month
            )
            .exclude(pk=payroll.pk)
            .exists()
        ):
            raise PayrollAlreadyExistsError(
                f"provider {provider_id}, {payroll.reference_month}"
            )
        provider = self._provider(provider_id)
        payroll.provider = provider
        payroll.base_value = provider.monthly_value
        payroll.advance_value = _default_advance(provider)

    def get_payroll_details(self, payroll_id: int) -> Dict:
        """
        Return the payroll in full, including the itemised breakdown.

        Args:
            payroll_id: payroll ID

        Returns:
            Dict holding every payroll field and its items

        Raises:
            PayrollNotFoundError: not the company's payroll.
        """
        payroll = self._payrolls().select_related("provider").filter(pk=payroll_id).first()
        if payroll is None:
            raise PayrollNotFoundError(f"payroll {payroll_id}")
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
