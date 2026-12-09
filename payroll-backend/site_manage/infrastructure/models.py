from decimal import Decimal

from django.db import models

from users.models import (
    Company,
    User,
)

# ==============================================================================
# CONFIGURATION & SUBSCRIPTION MODELS
# ==============================================================================


class TransportVoucherType(models.TextChoices):
    FIXED = "FIXED", "Fixed Monthly Amount"
    DYNAMIC_PER_DAY = "DYNAMIC_PER_DAY", "Dynamic per Worked Day"
    DYNAMIC_PER_TRIP = "DYNAMIC_PER_TRIP", "Dynamic per Trip Taken"


class BusinessDaysRule(models.TextChoices):
    WORKALENDAR = "WORKALENDAR", "Official Brazilian Calendar"
    FIXED_30 = "FIXED_30", "Fixed 30 Days"


class BasePayrollConfig(models.Model):
    """
    Abstract model holding the payroll calculation rules.

    Removes the duplication between PayrollMathTemplate and
    PayrollConfiguration.
    """

    overtime_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("50.00"),
        verbose_name="% Overtime",
    )
    night_shift_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("20.00"),
        verbose_name="% Night-Shift Premium",
    )
    holiday_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        verbose_name="% Holiday",
    )
    advance_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("40.00"),
        verbose_name="% Default Advance",
    )
    transport_voucher_type = models.CharField(
        max_length=20,
        choices=TransportVoucherType.choices,
        default=TransportVoucherType.DYNAMIC_PER_TRIP,
        verbose_name="Transport Voucher Type",
    )
    business_days_rule = models.CharField(
        max_length=20,
        choices=BusinessDaysRule.choices,
        default=BusinessDaysRule.WORKALENDAR,
        verbose_name="Business Days Rule",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PayrollMathTemplate(BasePayrollConfig):
    """
    Global payroll calculation templates.

    Lets a company be configured quickly from a set of predefined rules.
    """

    name = models.CharField(
        max_length=100, unique=True, verbose_name="Template Name"
    )
    description = models.TextField(blank=True, verbose_name="Description")
    is_default = models.BooleanField(
        default=False,
        verbose_name="System Default Template",
        help_text="When true, this is the immutable template used as the calculation baseline.",
    )

    class Meta:
        verbose_name = "Calculation Template"
        verbose_name_plural = "Calculation Templates"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(overtime_percentage__gte=0),
                name="template_overtime_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(holiday_percentage__gte=0),
                name="template_holiday_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(night_shift_percentage__gte=0),
                name="template_night_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(advance_percentage__gte=0, advance_percentage__lte=100),
                name="template_advance_pct_0_100",
            ),
        ]

    def __str__(self):
        return self.name


class PayrollConfiguration(BasePayrollConfig):
    """
    Per-company calculation configuration, attached via a OneToOne field.

    Replaces the former hardcoded global constants.
    """

    company = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        related_name="payroll_config",
        verbose_name="Company",
    )

    class Meta:
        verbose_name = "Payroll Configuration"
        verbose_name_plural = "Payroll Configurations"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(overtime_percentage__gte=0),
                name="config_overtime_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(holiday_percentage__gte=0),
                name="config_holiday_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(night_shift_percentage__gte=0),
                name="config_night_pct_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(advance_percentage__gte=0, advance_percentage__lte=100),
                name="config_advance_pct_0_100",
            ),
        ]

    def __str__(self):
        return f"Config: {self.company.name}"


# ==============================================================================
# PAYMENT MODELS
# ==============================================================================


class PaymentMethod(models.TextChoices):
    PIX = "PIX", "PIX"
    TED = "TED", "TED"
    TRANSFER = "TRANSFER", "Bank Transfer"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PAID = "PAID", "Paid"
    CANCELLED = "CANCELLED", "Cancelled"


class Provider(models.Model):
    """
    Service provider (PJ - "Pessoa Jurídica", a Brazilian company contract).
    """

    name = models.CharField(max_length=255, verbose_name="Name")
    document = models.CharField(
        max_length=14,
        verbose_name="CPF/CNPJ",
        null=True,
        blank=True,
        help_text="CPF (11 digits) or CNPJ (14 digits)",
    )
    role = models.CharField(max_length=100, verbose_name="Role/Job Title")

    # PJ contract settings
    monthly_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Contracted Monthly Value",
        help_text="Monthly amount agreed in the PJ contract",
    )
    monthly_hours = models.IntegerField(
        default=220,
        verbose_name="Monthly Workload",
        help_text="Working hours per month (default: 220h)",
    )
    advance_enabled = models.BooleanField(
        default=True, verbose_name="Receives a Mid-Month Advance"
    )
    advance_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("40.00"),
        verbose_name="Advance Percentage",
        help_text="Mid-month advance percentage (e.g. 40%)",
    )

    # Vale Transporte (Transportation Voucher) - Dynamic Configuration
    vt_enabled = models.BooleanField(
        default=False,
        verbose_name="Receives a Transport Voucher",
        help_text="When True, the voucher is computed automatically from the days worked",
    )
    vt_fare = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("4.60"),
        verbose_name="Ride Fare",
        help_text="Bus fare (e.g. R$ 4.60 in Belém)",
    )
    vt_trips_per_day = models.IntegerField(
        default=4,
        verbose_name="Trips per Day",
        help_text="Number of bus rides per day (e.g. 2, 4, 6, etc.)",
    )

    # Payment details
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.PIX,
        verbose_name="Payment Method",
    )

    # Banking Details
    pix_key = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="PIX Key"
    )
    bank_name = models.CharField(
        max_length=100, blank=True, null=True, verbose_name="Bank"
    )
    bank_agency = models.CharField(
        max_length=20, blank=True, null=True, verbose_name="Branch"
    )
    bank_account = models.CharField(
        max_length=30, blank=True, null=True, verbose_name="Account"
    )

    # Misc
    email = models.EmailField(blank=True, null=True, verbose_name="Email")
    description = models.TextField(blank=True, null=True, verbose_name="Description")

    # Multi-tenancy and authentication
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="providers",
        verbose_name="Company",
        help_text="Company that owns this provider",
    )
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="provider_profile",
        verbose_name="User",
        help_text="User linked to the provider (for login)",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Provider"
        verbose_name_plural = "Providers"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(monthly_value__gte=0),
                name="provider_monthly_value_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(vt_fare__gte=0),
                name="provider_vt_fare_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(advance_percentage__gte=0, advance_percentage__lte=100),
                name="provider_advance_pct_0_100",
            ),
        ]

    def __str__(self):
        return self.name


class Payment(models.Model):
    provider = models.ForeignKey(
        Provider, on_delete=models.CASCADE, related_name="payments"
    )
    reference = models.CharField(max_length=50, help_text="e.g. 01/2026")

    amount_base = models.DecimalField(max_digits=10, decimal_places=2)
    bonus = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discounts = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    total_calculated = models.DecimalField(
        max_digits=10, decimal_places=2, editable=False
    )

    status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )

    paid_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # Auto-calculate total before saving
        self.total_calculated = (
            (self.amount_base or Decimal(0))
            + (self.bonus or Decimal(0))
            - (self.discounts or Decimal(0))
        )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.provider.name} - {self.reference} ({self.status})"


# ==============================================================================
# PJ PAYROLL
# ==============================================================================


class PayrollStatus(models.TextChoices):
    """Payroll status"""

    DRAFT = "DRAFT", "Draft"
    CLOSED = "CLOSED", "Closed"
    PAID = "PAID", "Paid"


class Payroll(models.Model):
    """
    Monthly payroll for a PJ provider.

    This model stores one month's payroll: the hours worked, the overtime, the
    discounts and every computed amount.
    """

    # Identification
    provider = models.ForeignKey(
        Provider,
        on_delete=models.CASCADE,
        related_name="payrolls",
        verbose_name="Provider",
    )
    reference_month = models.CharField(
        max_length=7,
        verbose_name="Reference Month",
        help_text="Format: MM/YYYY (e.g. 01/2026)",
    )
    # Task T-06: `reference_month` is text ("MM/YYYY") and therefore sorts
    # lexicographically - '02/2026' comes before '12/2025'. This derived field
    # stores the first day of the month and is the real chronological ordering
    # key. It is filled in by `PayrollService` on every calculation, and for
    # pre-existing rows by data migration 0005.
    #
    # It is NOT exposed through the API: `PayrollSerializer` declares its fields
    # explicitly, and `reference_month` remains the public contract.
    reference_date = models.DateField(
        null=True,
        blank=True,
        editable=False,
        db_index=True,
        verbose_name="Reference Month (date)",
        help_text=(
            "Derived from reference_month (day 1 of the month). Internal use: "
            "chronological ordering and filters. Not part of the API."
        ),
    )

    # Proportional salary (optional - for mid-month hiring)
    hired_date = models.DateField(
        null=True,
        blank=True,
        verbose_name="Hiring/Start Date in the Month",
        help_text="When set, the salary is prorated over the days worked",
    )
    worked_days = models.IntegerField(
        default=0,
        editable=False,
        verbose_name="Worked Days",
        help_text="Computed automatically when hired_date is set (0 = full month)",
    )
    proportional_base_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Proportional Base Salary",
        help_text="Computed automatically when hired_date is set",
    )

    # Base amounts
    base_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Monthly Base Value",
        help_text="The contract's monthly amount",
    )
    hourly_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
        verbose_name="Hourly Rate",
        help_text="Computed automatically",
    )

    # Advance
    advance_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Mid-Month Advance",
    )
    remaining_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
        verbose_name="Balance After the Advance",
        help_text="Computed automatically",
    )

    # Hours worked (overtime / special)
    overtime_hours_50 = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Overtime Hours +50%",
        help_text="Overtime hours at a +50% premium",
    )
    holiday_hours = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Holiday Hours",
        help_text="Hours worked on holidays (+100% premium)",
    )
    night_hours = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Night Hours",
        help_text="Hours eligible for the night-shift premium (+20%)",
    )

    # Absences and variable discounts
    late_minutes = models.IntegerField(
        default=0,
        verbose_name="Late Minutes",
        help_text="Total late minutes in the month",
    )
    absence_days = models.IntegerField(
        default=0,
        verbose_name="Absence Days",
        help_text="Number of absence days in the month (drives the voucher and the discount)",
    )
    absence_hours = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Absence Hours",
        help_text="DEPRECATED: use absence_days. Kept for compatibility.",
    )
    manual_discounts = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Manual Discounts",
        help_text="Any other discounts to apply",
    )

    # Vale Transporte (calculated)
    vt_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Computed Transport Voucher",
        help_text="Computed automatically: trips x fare x worked days",
    )
    vt_discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Transport Voucher Discount",
        help_text="DEPRECATED: use vt_value. Kept for compatibility.",
    )

    # Computed amounts - earnings
    overtime_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Overtime Amount",
    )
    holiday_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Holiday Amount",
    )
    dsr_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="DSR",
    )
    night_shift_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Night-Shift Premium",
    )
    total_earnings = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Total Earnings",
    )

    # Computed amounts - discounts
    late_discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Lateness Discount",
    )
    absence_discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Absence Discount",
    )
    # dsr_on_absences was REMOVED - a CLT concept, not applicable to PJ
    total_discounts = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Total Discounts",
    )

    # Final amounts
    gross_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Gross Value",
    )
    net_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        editable=False,
        verbose_name="Net Value",
    )

    # Status and bookkeeping
    status = models.CharField(
        max_length=20,
        choices=PayrollStatus.choices,
        default=PayrollStatus.DRAFT,
        verbose_name="Status",
    )
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name="Notes",
        help_text="Free-form notes about this payroll",
    )

    # Dates
    closed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Closed At"
    )
    paid_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Paid At"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Created At")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Updated At")

    class Meta:
        verbose_name = "Payroll"
        verbose_name_plural = "Payrolls"
        unique_together = ["provider", "reference_month"]
        # T-06: chronological ordering, not lexicographic. `reference_month`
        # remains the unique key and the public field; `reference_date` exists
        # only to order by.
        ordering = ["-reference_date", "provider__name"]
        indexes = [
            models.Index(fields=["provider", "reference_month"]),
            models.Index(fields=["status"]),
            # Indexes tuned for the dashboard
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["reference_month", "status"]),
            models.Index(fields=["-created_at"]),  # For recent_activity
            # Backs the default ordering declared above.
            models.Index(fields=["-reference_date", "provider"]),
        ]
        # `net_value` is deliberately NOT constrained: discounts can exceed
        # earnings (finding N-7 in docs/BACKLOG.md), and what to do then is a
        # business decision. See migration 0010.
        constraints = [
            models.CheckConstraint(
                condition=models.Q(base_value__gte=0),
                name="payroll_base_value_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.provider.name} - {self.reference_month} (R$ {self.net_value})"


class ItemType(models.TextChoices):
    """Payroll item type"""

    CREDIT = "CREDIT", "Credit"
    DEBIT = "DEBIT", "Debit"


class PayrollItem(models.Model):
    """
    A single line of the payroll breakdown (for transparency).

    Lets each component of the payroll be inspected on its own, making the
    calculations easier to follow.
    """

    payroll = models.ForeignKey(
        Payroll,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Payroll",
    )
    type = models.CharField(
        max_length=10, choices=ItemType.choices, verbose_name="Type"
    )
    description = models.CharField(max_length=200, verbose_name="Description")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Amount")

    class Meta:
        verbose_name = "Payroll Item"
        verbose_name_plural = "Payroll Items"
        ordering = ["type", "description"]

    def __str__(self):
        return f"{self.description}: R$ {self.amount}"
