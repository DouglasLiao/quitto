import csv
import io
import logging
from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from site_manage.application.commands._formatting import format_brl
from site_manage.infrastructure.models import Payroll

logger = logging.getLogger(__name__)


def _amount(value):
    """Report layout: comma decimal separator, no thousands separator."""
    return format_brl(value, group_thousands=False)


class ReportService:
    def generate_monthly_summary(self, company_id, reference_month):
        """
        Build a CSV report summarising a given month's payrolls.
        """
        logger.info(
            f"Starting CSV report generation for company {company_id} and "
            f"month {reference_month}"
        )

        if not reference_month:
            logger.error("Reference month was not provided")
            raise ValueError("Reference month was not provided")

        try:
            ref_date = datetime.strptime(reference_month, "%m/%Y")
            # T-09: "today" comes from the timezone Django is configured with,
            # not from the process' local clock. Close to midnight on the 1st,
            # using `datetime.now()` wrongly allowed (or blocked) a month.
            today = timezone.localdate()
            current_month_start = datetime(today.year, today.month, 1)

            if ref_date >= current_month_start:
                logger.warning(
                    f"Attempt to build a report for a month that has not ended: "
                    f"{reference_month}"
                )
                raise ValueError("Reports can only be generated for months that have ended.")
        except ValueError as e:
            if "Reports can only" in str(e):
                raise
            logger.error(f"Invalid date format: {e}")
            raise ValueError("Invalid date format. Use MM/YYYY")

        # 1. Fetch the data
        payrolls = (
            Payroll.objects.filter(
                provider__company_id=company_id, reference_month=reference_month
            )
            .select_related("provider")
            .order_by("provider__name")
        )

        count = payrolls.count()
        logger.info(f"Found {count} payrolls for the period")

        if count == 0:
            logger.warning("No data found for the period")

        # 2. Build the CSV buffer
        # NOTE: the ";" delimiter and the comma decimal separator are kept on
        # purpose - they are what Brazilian Excel expects, a locale concern
        # rather than a language one.
        output = io.StringIO()
        writer = csv.writer(output, delimiter=";", quoting=csv.QUOTE_MINIMAL)

        # 3. Header row
        headers = [
            "Provider",
            "Role",
            "Reference Month",
            "Status",
            "Base Value",
            "Earnings",
            "Discounts",
            "Net Value",
            "Paid At",
        ]
        writer.writerow(headers)

        # 4. Data rows
        total_gross = Decimal("0.00")
        total_earnings = Decimal("0.00")
        total_discounts = Decimal("0.00")
        total_net = Decimal("0.00")

        for payroll in payrolls:
            # Accumulate the totals
            total_gross += payroll.base_value
            total_earnings += payroll.total_earnings
            total_discounts += payroll.total_discounts
            total_net += payroll.net_value

            # Format values
            base_str = _amount(payroll.base_value)
            earn_str = _amount(payroll.total_earnings)
            disc_str = _amount(payroll.total_discounts)
            net_str = _amount(payroll.net_value)
            paid_at = payroll.paid_at.strftime("%d/%m/%Y") if payroll.paid_at else "-"

            writer.writerow(
                [
                    payroll.provider.name,
                    payroll.provider.role,
                    payroll.reference_month,
                    payroll.get_status_display(),
                    base_str,
                    earn_str,
                    disc_str,
                    net_str,
                    paid_at,
                ]
            )

        # 5. Totals row
        writer.writerow([])  # Empty line
        writer.writerow(
            [
                "TOTALS",
                "",
                "",
                "",
                _amount(total_gross),
                _amount(total_earnings),
                _amount(total_discounts),
                _amount(total_net),
                "",
            ]
        )

        # 6. Return the bytes buffer
        # Convert StringIO to BytesIO for consistency with previous return type
        bytes_output = io.BytesIO()
        bytes_output.write(output.getvalue().encode("utf-8-sig"))  # BOM for Excel
        bytes_output.seek(0)
        return bytes_output

    def get_filename(self, reference_month):
        month_str = reference_month.replace("/", "-")
        return f"monthly_report_{month_str}.csv"
