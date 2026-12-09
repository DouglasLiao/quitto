import re
from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from core.messages import ErrorMessages

from site_manage.infrastructure.models import (
    Payment,
    Payroll,
    PayrollConfiguration,
    PayrollItem,
    PayrollMathTemplate,
    Provider,
)

# ==============================================================================
# RANGE VALIDATION (T-21)
# ==============================================================================
# The database enforces these ranges with CHECK constraints (migration 0009).
# Validating here as well turns an input mistake into a 400 with a field error
# instead of an IntegrityError (500) raised by PostgreSQL.


def _non_negative(value):
    if value is not None and value < 0:
        raise serializers.ValidationError(ErrorMessages.VALIDATION_NEGATIVE_VALUE)
    return value


def _percentage_0_100(value):
    if value is not None and not (0 <= value <= 100):
        raise serializers.ValidationError(
            ErrorMessages.VALIDATION_PERCENTAGE_OUT_OF_RANGE
        )
    return value


class _PayrollRulesRangeValidationMixin:
    """Ranges shared by PayrollMathTemplate and PayrollConfiguration."""

    def validate_overtime_percentage(self, value):
        return _non_negative(value)

    def validate_holiday_percentage(self, value):
        return _non_negative(value)

    def validate_night_shift_percentage(self, value):
        return _non_negative(value)

    def validate_advance_percentage(self, value):
        return _percentage_0_100(value)


# ==============================================================================
# CONFIGURATION & SUBSCRIPTION SERIALIZERS
# ==============================================================================


class PayrollMathTemplateSerializer(
    _PayrollRulesRangeValidationMixin, serializers.ModelSerializer
):
    """Serializer for the global calculation templates."""

    business_days_rule_display = serializers.CharField(
        source="get_business_days_rule_display", read_only=True
    )
    transport_voucher_type_display = serializers.CharField(
        source="get_transport_voucher_type_display", read_only=True
    )

    class Meta:
        model = PayrollMathTemplate
        fields = "__all__"
        read_only_fields = ["created_at", "updated_at", "is_default"]


class PayrollConfigurationSerializer(
    _PayrollRulesRangeValidationMixin, serializers.ModelSerializer
):
    """Serializer for a company's own configuration."""

    business_days_rule_display = serializers.CharField(
        source="get_business_days_rule_display", read_only=True
    )
    transport_voucher_type_display = serializers.CharField(
        source="get_transport_voucher_type_display", read_only=True
    )
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = PayrollConfiguration
        fields = "__all__"
        read_only_fields = ["company", "created_at", "updated_at"]


# ==============================================================================
# PROVIDER SERIALIZERS
# ==============================================================================


class ProviderSerializer(serializers.ModelSerializer):
    """Full serializer for Provider."""

    def to_internal_value(self, data):
        """Convert the BRL layout (1.000,00) into a Python decimal."""
        if "monthly_value" in data and isinstance(data["monthly_value"], str):
            val = data["monthly_value"]
            # Check if it has comma (BRL format like 1.000,00)
            if "," in val:
                data["monthly_value"] = val.replace(".", "").replace(",", ".")
            # If no comma but has dot, assume US format (2200.00)
            # Do nothing, let Django handle it
            pass
        if "vt_fare" in data and isinstance(data["vt_fare"], str):
            val = data["vt_fare"].strip()
            if not val:
                data["vt_fare"] = "0.00"
            else:
                # Check if it has comma (BRL format like 4,60 or 1.000,00)
                if "," in val:
                    data["vt_fare"] = val.replace(".", "").replace(",", ".")
                # If no comma but has dot, assume US format (4.60) or simple number
                # Do nothing, let Django handle "4.60"
                pass

        return super().to_internal_value(data)

    def validate_monthly_value(self, value):
        return _non_negative(value)

    def validate_vt_fare(self, value):
        return _non_negative(value)

    def validate_advance_percentage(self, value):
        return _percentage_0_100(value)

    class Meta:
        model = Provider
        fields = "__all__"
        read_only_fields = ["company", "user", "created_at", "updated_at"]


class ProviderLightSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list endpoints (essential fields only)."""

    class Meta:
        model = Provider
        fields = [
            "id",
            "name",
            "role",
            "monthly_value",
            "vt_enabled",
            "vt_fare",
            "vt_trips_per_day",
        ]


class _LenientDecimalField(serializers.Field):
    """
    A decimal accepted as a JSON number or a string, whitespace allowed.

    Kept lenient on purpose: it reproduces the parsing the bulk VT fare view
    did by hand, so blank means "required" and anything `Decimal` rejects is
    "invalid", with the project's message keys.
    """

    default_error_messages = {
        "required": ErrorMessages.VALIDATION_REQUIRED,
        "null": ErrorMessages.VALIDATION_REQUIRED,
        "invalid": ErrorMessages.VALIDATION_INVALID_VALUE,
    }

    def to_internal_value(self, data):
        if str(data).strip() == "":
            self.fail("required")
        try:
            value = Decimal(str(data))
        except (InvalidOperation, TypeError, ValueError):
            self.fail("invalid")
        if not value.is_finite():
            self.fail("invalid")
        return value

    def to_representation(self, value):
        return str(value)


class BulkVTFareSerializer(serializers.Serializer):
    """Input of `POST /providers/bulk-vt-fare/`."""

    vt_fare = _LenientDecimalField()

    def validate_vt_fare(self, value):
        _non_negative(value)
        # Provider.vt_fare is DecimalField(max_digits=5, decimal_places=2).
        if value >= Decimal("1000"):
            raise serializers.ValidationError(
                ErrorMessages.PROVIDER_VT_FARE_LIMIT_EXCEEDED
            )
        return value


# ==============================================================================
# PAYMENT SERIALIZERS (kept for backwards compatibility)
# ==============================================================================


class PaymentSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.name", read_only=True)

    class Meta:
        model = Payment
        fields = "__all__"


# ==============================================================================
# PAYROLL SERIALIZERS
# ==============================================================================


class PayrollItemSerializer(serializers.ModelSerializer):
    """Serializer for a single payroll breakdown line."""

    type_display = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = PayrollItem
        fields = ["id", "type", "type_display", "description", "amount"]


class PayrollSerializer(serializers.ModelSerializer):
    """
    Basic serializer for Payroll (without the nested items).
    Used for list views.
    """

    provider_name = serializers.CharField(source="provider.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Payroll
        fields = [
            "id",
            "provider",
            "provider_name",
            "reference_month",
            # Proportional salary
            "hired_date",
            "worked_days",
            "proportional_base_value",
            "status",
            "status_display",
            # Base values
            "base_value",
            "hourly_rate",
            "advance_value",
            "remaining_value",
            # Hours
            "overtime_hours_50",
            "holiday_hours",
            "night_hours",
            "late_minutes",
            "absence_days",
            "absence_hours",
            # Variable discounts
            "manual_discounts",
            "vt_value",
            "vt_discount",
            # Computed values - Earnings
            "overtime_amount",
            "holiday_amount",
            "dsr_amount",
            "night_shift_amount",
            "total_earnings",
            # Computed values - Discounts
            "late_discount",
            "absence_discount",
            "total_discounts",
            # Totals
            "gross_value",
            "net_value",
            # Metadata
            "notes",
            "closed_at",
            "paid_at",
            "created_at",
            "updated_at",
        ]

        # Every computed field is read-only
        read_only_fields = [
            "worked_days",
            "proportional_base_value",
            "hourly_rate",
            "remaining_value",
            "overtime_amount",
            "holiday_amount",
            "dsr_amount",
            "night_shift_amount",
            "total_earnings",
            "late_discount",
            "absence_discount",
            "vt_value",
            "total_discounts",
            "gross_value",
            "net_value",
            "closed_at",
            "paid_at",
            "created_at",
            "updated_at",
        ]


class PayrollDetailSerializer(PayrollSerializer):
    """
    Detailed serializer for Payroll (with nested items and full provider).
    Used by the detail view.
    """

    items = PayrollItemSerializer(many=True, read_only=True)
    provider = ProviderLightSerializer(read_only=True)

    class Meta(PayrollSerializer.Meta):
        fields = PayrollSerializer.Meta.fields + ["items"]


class PayrollCreateSerializer(serializers.Serializer):
    """
    Serializer that creates a payroll through PayrollService.

    This endpoint computes every payroll amount automatically from the hours
    worked and the discounts supplied, using the following formulas:

    **Automatic calculations:**

    1. **Hourly rate** = contract_value / 220h
    2. **Advance** = contract_value x advance_percentage
    3. **Overtime +50%** = hours x (hourly_rate x 1.5)
    4. **Holiday** = hours x (hourly_rate x 2.0)
    5. **DSR** = total_overtime x 16.67%
    6. **Night-shift premium** = hours x (hourly_rate x 0.20)
    7. **Lateness discount** = (minutes / 60) x hourly_rate
    8. **Absence discount** = hours x hourly_rate
    9. **DSR over absences** = absence_discount x 16.67%

    **Example request:**
    ```json
    {
      "provider_id": 1,
      "reference_month": "01/2026",
      "overtime_hours_50": 10,
      "holiday_hours": 8,
      "night_hours": 20,
      "late_minutes": 30,
      "absence_hours": 8,
      "manual_discounts": 0,
      "notes": "January payroll"
    }
    ```

    **Example response (201 Created):**
    ```json
    {
      "id": 1,
      "provider_name": "Jane Doe",
      "reference_month": "01/2026",
      "base_value": "2200.00",
      "hourly_rate": "10.00",
      "advance_value": "880.00",
      "overtime_amount": "150.00",
      "holiday_amount": "160.00",
      "dsr_amount": "25.00",
      "night_shift_amount": "40.00",
      "total_earnings": "1695.00",
      "late_discount": "5.00",
      "absence_discount": "80.00",
      "dsr_on_absences": "13.33",
      "vt_discount": "202.40",
      "total_discounts": "300.73",
      "net_value": "1394.27",
      "status": "DRAFT",
      "items": [...]
    }
    ```
    """

    provider_id = serializers.IntegerField(help_text="Provider ID")
    reference_month = serializers.CharField(
        max_length=7, help_text="Reference month (format: MM/YYYY, e.g. 01/2026)"
    )

    # Hours worked (optional, default 0)
    overtime_hours_50 = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        required=False,
        help_text="Overtime hours at a +50% premium",
    )
    holiday_hours = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        required=False,
        help_text="Hours worked on holidays (+100% premium)",
    )
    night_hours = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        required=False,
        help_text="Hours eligible for the night-shift premium (+20%)",
    )

    # Discounts (optional, default 0)
    late_minutes = serializers.IntegerField(
        default=0, required=False, help_text="Total late minutes in the month"
    )
    absence_days = serializers.IntegerField(
        default=0,
        required=False,
        help_text=(
            "Absence days in the month (drives the voucher and the discount)"
        ),
    )
    absence_hours = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        required=False,
        help_text="Absence hours (DEPRECATED: use absence_days)",
    )
    manual_discounts = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        required=False,
        help_text="Any other manual discounts",
    )

    # Advance (optional; computed automatically when omitted)
    advance_already_paid = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        help_text="Advance already paid (computed automatically when omitted)",
    )

    # Notes
    notes = serializers.CharField(
        required=False, allow_blank=True, help_text="Notes about this payroll"
    )

    def validate_reference_month(self, value):
        """Validate the reference month format."""
        if not re.match(r"^\d{2}/\d{4}$", value):
            raise serializers.ValidationError(
                ErrorMessages.INVALID_REFERENCE_MONTH_FORMAT
            )
        return value

    def validate(self, data):
        """General validation."""
        # Hours must not be negative
        for field in [
            "overtime_hours_50",
            "holiday_hours",
            "night_hours",
            "absence_hours",
        ]:
            if data.get(field, 0) < 0:
                raise serializers.ValidationError(
                    {field: ErrorMessages.VALIDATION_NEGATIVE_VALUE}
                )

        # Validate late minutes
        if data.get("late_minutes", 0) < 0:
            raise serializers.ValidationError(
                {"late_minutes": ErrorMessages.VALIDATION_NEGATIVE_VALUE}
            )

        return data


class PayrollUpdateSerializer(serializers.Serializer):
    """
    Serializer that recalculates/updates a payroll (editable fields only).
    """

    overtime_hours_50 = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    holiday_hours = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    night_hours = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    late_minutes = serializers.IntegerField(required=False)
    absence_days = serializers.IntegerField(required=False)
    absence_hours = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    manual_discounts = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    vt_discount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False
    )
    notes = serializers.CharField(required=False, allow_blank=True)

    # Structural fields (editable)
    provider_id = serializers.IntegerField(
        required=False, help_text="ID of the new provider (if changed)"
    )
    hired_date = serializers.DateField(
        required=False, allow_null=True, help_text="Start date within the month"
    )
