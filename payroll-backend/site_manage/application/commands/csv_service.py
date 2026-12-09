"""
CSV export service for payrolls.

Replaces the former ExcelService, following the request to use open formats.
"""

import csv
import unicodedata
from io import StringIO


class CsvService:
    """Service that builds payroll CSV files."""

    def __init__(self):
        self.output = StringIO()
        self.output.write("sep=;\n")
        self.writer = csv.writer(self.output, delimiter=";", quoting=csv.QUOTE_MINIMAL)

    @staticmethod
    def _format_currency(value):
        """
        Format a Decimal as a string using the Brazilian convention.

        NOTE: the comma decimal separator is kept on purpose - a locale concern
        rather than a language one.
        """
        if value is None:
            return "0,00"

        # Convert to float for formatting
        float_value = float(value)

        # Apply the Brazilian thousand/decimal separators
        return (
            f"{float_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )

    def generate_payroll_csv(self, payroll):
        """
        Build the complete CSV file for a payroll.
        """
        # Header
        self.writer.writerow(["PAYROLL"])
        self.writer.writerow([f"Reference Month: {payroll.reference_month}"])
        self.writer.writerow([])

        # Provider details
        self.writer.writerow(["PROVIDER DETAILS"])
        self.writer.writerow(["Name:", payroll.provider.name])
        self.writer.writerow(["Role:", payroll.provider.role])
        self.writer.writerow(
            ["Monthly Base Salary:", self._format_currency(payroll.base_value)]
        )
        self.writer.writerow(
            ["Hourly Rate:", self._format_currency(payroll.hourly_rate)]
        )
        self.writer.writerow([])

        # Earnings
        self.writer.writerow(["EARNINGS"])
        self.writer.writerow(["Description", "Amount"])

        self.writer.writerow(
            [
                "Base salary (after the advance)",
                self._format_currency(payroll.remaining_value),
            ]
        )

        if payroll.overtime_hours_50 > 0:
            self.writer.writerow(
                [
                    f"Overtime +50% ({payroll.overtime_hours_50}h)",
                    self._format_currency(payroll.overtime_amount),
                ]
            )

        if payroll.holiday_hours > 0:
            self.writer.writerow(
                [
                    f"Holidays worked ({payroll.holiday_hours}h)",
                    self._format_currency(payroll.holiday_amount),
                ]
            )

        if payroll.dsr_amount > 0:
            self.writer.writerow(
                [
                    "DSR (Descanso Semanal Remunerado)",
                    self._format_currency(payroll.dsr_amount),
                ]
            )

        if payroll.night_hours > 0:
            self.writer.writerow(
                [
                    f"Night-shift premium ({payroll.night_hours}h)",
                    self._format_currency(payroll.night_shift_amount),
                ]
            )

        self.writer.writerow(
            ["TOTAL EARNINGS", self._format_currency(payroll.total_earnings)]
        )
        self.writer.writerow([])

        # Discounts
        self.writer.writerow(["DISCOUNTS"])
        self.writer.writerow(["Description", "Amount"])

        self.writer.writerow(
            [
                f"Mid-month advance ({float(payroll.advance_value / payroll.base_value * 100):.0f}%)",
                self._format_currency(payroll.advance_value),
            ]
        )

        if payroll.late_minutes > 0:
            self.writer.writerow(
                [
                    f"Lateness ({payroll.late_minutes} minutes)",
                    self._format_currency(payroll.late_discount),
                ]
            )

        if payroll.absence_hours > 0:
            self.writer.writerow(
                [
                    f"Absences ({payroll.absence_hours}h)",
                    self._format_currency(payroll.absence_discount),
                ]
            )

        if payroll.vt_discount > 0:
            self.writer.writerow(
                ["Transport voucher", self._format_currency(payroll.vt_discount)]
            )

        if payroll.manual_discounts > 0:
            self.writer.writerow(
                ["Manual discounts", self._format_currency(payroll.manual_discounts)]
            )

        self.writer.writerow(
            ["TOTAL DISCOUNTS", self._format_currency(payroll.total_discounts)]
        )
        self.writer.writerow([])

        # Net amount
        self.writer.writerow(
            ["NET AMOUNT PAYABLE", self._format_currency(payroll.net_value)]
        )
        self.writer.writerow([])

        # Notes
        if payroll.advance_value > 0:
            self.writer.writerow(
                [
                    f"Note: an advance of "
                    f"{self._format_currency(payroll.advance_value)} was already "
                    f"paid earlier."
                ]
            )

        if payroll.notes:
            self.writer.writerow(["Notes:", payroll.notes])

        self.writer.writerow([])
        self.writer.writerow(
            ["Document generated automatically by the PJ Payroll System"]
        )

        # Return the StringIO contents
        return self.output.getvalue().encode(
            "utf-8-sig"
        )  # UTF-8 with BOM so Excel renders accented characters correctly

    @staticmethod
    def get_filename(payroll):
        """
        Build the CSV file name.
        """
        # Normalise the provider name
        provider_name = payroll.provider.name.lower()
        provider_name = unicodedata.normalize("NFKD", provider_name)
        provider_name = provider_name.encode("ascii", "ignore").decode("ascii")
        provider_name = provider_name.replace(" ", "_")

        # Normalise the month
        month = payroll.reference_month.replace("/", "_")

        return f"payroll_{provider_name}_{month}.csv"
