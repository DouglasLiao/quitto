import csv
import io
import logging
from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from site_manage.application.queries.selectors import payroll_list_for_month
from site_manage.application.reports._formatting import format_brl
from site_manage.domain.exceptions import ReportUnavailableError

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
            "Starting CSV report generation for company %s and month %s",
            company_id,
            reference_month,
        )

        if not reference_month:
            raise ReportUnavailableError("reference month was not provided")

        try:
            ref_date = datetime.strptime(reference_month, "%m/%Y")
        except ValueError as exc:
            raise ReportUnavailableError(f"malformed month {reference_month!r}") from exc
        # T-09: "today" comes from the timezone Django is configured with, not
        # from the process' local clock. Close to midnight on the 1st, using
        # `datetime.now()` wrongly allowed (or blocked) a month.
        today = timezone.localdate()
        current_month_start = datetime(today.year, today.month, 1)
        if ref_date >= current_month_start:
            raise ReportUnavailableError(f"month {reference_month} has not ended")

        # 1. Fetch the data
        payrolls = payroll_list_for_month(
            company_id=company_id, reference_month=reference_month
        )
        if not payrolls:
            logger.info("No payrolls for company %s in %s", company_id, reference_month)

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
