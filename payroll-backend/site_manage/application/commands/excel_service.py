"""
Excel export service for payrolls.

This module uses openpyxl to build formatted Excel files holding the payroll's
full breakdown.
"""

import unicodedata
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


class ExcelService:
    """Service that builds payroll Excel files."""

    # Formatting colours
    COLOR_HEADER = "4472C4"  # Blue
    COLOR_SECTION = "D9E1F2"  # Light blue
    COLOR_TOTAL = "FFC000"  # Orange
    COLOR_FINAL = "70AD47"  # Green

    def __init__(self):
        self.wb = None
        self.ws = None

    @staticmethod
    def _format_currency(value):
        """
        Format a Decimal as a string using the Brazilian convention.

        NOTE: the "R$ 1.234,56" layout is kept on purpose - a locale concern
        rather than a language one.

        Args:
            value: the Decimal amount

        Returns:
            The formatted string (e.g. "R$ 1.234,56")
        """
        if value is None:
            return "R$ 0,00"

        # Convert to float for formatting
        float_value = float(value)

        # Apply the Brazilian thousand/decimal separators
        formatted = (
            f"R$ {float_value:,.2f}".replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

        return formatted

    def _apply_header_style(self, cell, font_size=12, bg_color=None):
        """
        Apply the header style to a cell.

        Args:
            cell: the openpyxl cell
            font_size: font size
            bg_color: background colour (hex, without the #)
        """
        cell.font = Font(bold=True, size=font_size)
        cell.alignment = Alignment(horizontal="left", vertical="center")

        if bg_color:
            cell.fill = PatternFill(
                start_color=bg_color, end_color=bg_color, fill_type="solid"
            )

    def _apply_value_style(self, cell, bold=False, align="right"):
        """
        Apply the style used for amount cells.

        Args:
            cell: the openpyxl cell
            bold: whether the text should be bold
            align: alignment ('left', 'right', 'center')
        """
        if bold:
            cell.font = Font(bold=True)

        cell.alignment = Alignment(horizontal=align, vertical="center")

    def _apply_border(self, cell, style="thin"):
        """
        Apply a border to a cell.

        Args:
            cell: the openpyxl cell
            style: border style ('thin', 'medium', 'thick')
        """
        side = Side(style=style)
        cell.border = Border(left=side, right=side, top=side, bottom=side)

    def _apply_top_border(self, cell, style="thin"):
        """Apply only a top border to the cell."""
        side = Side(style=style)
        cell.border = Border(top=side)

    def generate_payroll_excel(self, payroll):
        """
        Build the complete Excel file for a payroll.

        Args:
            payroll: a Payroll model instance

        Returns:
            BytesIO: the in-memory Excel file, ready to download
        """
        # Create the workbook and worksheet
        self.wb = Workbook()
        self.ws = self.wb.active
        assert self.ws is not None
        self.ws.title = "Payroll"

        # Set the column widths
        self.ws.column_dimensions["A"].width = 40
        self.ws.column_dimensions["B"].width = 20

        current_row = 1

        # ============================================================
        # HEADER
        # ============================================================

        # Main title
        title_cell = self.ws.cell(row=current_row, column=1, value="PAYROLL")
        title_cell.font = Font(bold=True, size=16)
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        self.ws.merge_cells(f"A{current_row}:B{current_row}")
        current_row += 1

        # Reference month
        month_cell = self.ws.cell(
            row=current_row,
            column=1,
            value=f"Reference Month: {payroll.reference_month}",
        )
        month_cell.font = Font(bold=True, size=12)
        self.ws.merge_cells(f"A{current_row}:B{current_row}")
        current_row += 2

        # ============================================================
        # PROVIDER DETAILS
        # ============================================================

        provider_header = self.ws.cell(row=current_row, column=1, value="PROVIDER")
        self._apply_header_style(
            provider_header, font_size=12, bg_color=self.COLOR_SECTION
        )
        self.ws.merge_cells(f"A{current_row}:B{current_row}")
        current_row += 1

        # Name
        self.ws.cell(row=current_row, column=1, value="Name:")
        name_cell = self.ws.cell(row=current_row, column=2, value=payroll.provider.name)
        name_cell.font = Font(bold=True)
        current_row += 1

        # Role
        self.ws.cell(row=current_row, column=1, value="Role:")
        self.ws.cell(row=current_row, column=2, value=payroll.provider.role)
        current_row += 1

        # Base salary
        self.ws.cell(row=current_row, column=1, value="Monthly Base Salary:")
        base_cell = self.ws.cell(
            row=current_row, column=2, value=self._format_currency(payroll.base_value)
        )
        self._apply_value_style(base_cell, bold=True)
        current_row += 1

        # Hourly rate
        self.ws.cell(row=current_row, column=1, value="Hourly Rate:")
        hourly_cell = self.ws.cell(
            row=current_row, column=2, value=self._format_currency(payroll.hourly_rate)
        )
        self._apply_value_style(hourly_cell)
        current_row += 2

        # ============================================================
        # EARNINGS
        # ============================================================

        earnings_header = self.ws.cell(row=current_row, column=1, value="EARNINGS")
        self._apply_header_style(
            earnings_header, font_size=12, bg_color=self.COLOR_HEADER
        )
        value_header = self.ws.cell(row=current_row, column=2, value="Amount")
        self._apply_header_style(value_header, font_size=12, bg_color=self.COLOR_HEADER)
        value_header.alignment = Alignment(horizontal="right", vertical="center")
        current_row += 1

        # Earnings rows
        earnings = [
            ("Base salary (after the advance)", payroll.remaining_value),
        ]

        if payroll.overtime_hours_50 > 0:
            earnings.append(
                (
                    f"Overtime +50% ({payroll.overtime_hours_50}h)",
                    payroll.overtime_amount,
                )
            )

        if payroll.holiday_hours > 0:
            earnings.append(
                (
                    f"Holidays worked ({payroll.holiday_hours}h)",
                    payroll.holiday_amount,
                )
            )

        if payroll.dsr_amount > 0:
            earnings.append(
                ("DSR (Descanso Semanal Remunerado)", payroll.dsr_amount)
            )

        if payroll.night_hours > 0:
            earnings.append(
                (
                    f"Night-shift premium ({payroll.night_hours}h)",
                    payroll.night_shift_amount,
                )
            )

        # Write the earnings rows into the sheet
        for description, amount in earnings:
            self.ws.cell(row=current_row, column=1, value=description)
            value_cell = self.ws.cell(
                row=current_row, column=2, value=self._format_currency(amount)
            )
            self._apply_value_style(value_cell)
            current_row += 1

        # Earnings total
        self._apply_top_border(self.ws.cell(row=current_row, column=1), style="medium")
        self._apply_top_border(self.ws.cell(row=current_row, column=2), style="medium")

        total_earnings_label = self.ws.cell(
            row=current_row, column=1, value="TOTAL EARNINGS"
        )
        total_earnings_label.font = Font(bold=True)
        total_earnings_label.fill = PatternFill(
            start_color=self.COLOR_TOTAL, end_color=self.COLOR_TOTAL, fill_type="solid"
        )

        total_earnings_value = self.ws.cell(
            row=current_row,
            column=2,
            value=self._format_currency(payroll.total_earnings),
        )
        total_earnings_value.font = Font(bold=True)
        total_earnings_value.alignment = Alignment(
            horizontal="right", vertical="center"
        )
        total_earnings_value.fill = PatternFill(
            start_color=self.COLOR_TOTAL, end_color=self.COLOR_TOTAL, fill_type="solid"
        )
        current_row += 2

        # ============================================================
        # DISCOUNTS
        # ============================================================

        discounts_header = self.ws.cell(row=current_row, column=1, value="DISCOUNTS")
        self._apply_header_style(
            discounts_header, font_size=12, bg_color=self.COLOR_HEADER
        )
        value_header2 = self.ws.cell(row=current_row, column=2, value="Amount")
        self._apply_header_style(
            value_header2, font_size=12, bg_color=self.COLOR_HEADER
        )
        value_header2.alignment = Alignment(horizontal="right", vertical="center")
        current_row += 1

        # Discount rows
        discounts = [
            (
                f"Mid-month advance ({float(payroll.advance_value / payroll.base_value * 100):.0f}%)",
                payroll.advance_value,
            ),
        ]

        if payroll.late_minutes > 0:
            discounts.append(
                (f"Lateness ({payroll.late_minutes} minutes)", payroll.late_discount)
            )

        if payroll.absence_hours > 0:
            discounts.append(
                (f"Absences ({payroll.absence_hours}h)", payroll.absence_discount)
            )

        if payroll.vt_discount > 0:
            discounts.append(("Transport voucher", payroll.vt_discount))

        if payroll.manual_discounts > 0:
            discounts.append(("Manual discounts", payroll.manual_discounts))

        # Write the discount rows into the sheet
        for description, amount in discounts:
            self.ws.cell(row=current_row, column=1, value=description)
            value_cell = self.ws.cell(
                row=current_row, column=2, value=self._format_currency(amount)
            )
            self._apply_value_style(value_cell)
            current_row += 1

        # Discounts total
        self._apply_top_border(self.ws.cell(row=current_row, column=1), style="medium")
        self._apply_top_border(self.ws.cell(row=current_row, column=2), style="medium")

        total_discounts_label = self.ws.cell(
            row=current_row, column=1, value="TOTAL DISCOUNTS"
        )
        total_discounts_label.font = Font(bold=True)
        total_discounts_label.fill = PatternFill(
            start_color=self.COLOR_TOTAL, end_color=self.COLOR_TOTAL, fill_type="solid"
        )

        total_discounts_value = self.ws.cell(
            row=current_row,
            column=2,
            value=self._format_currency(payroll.total_discounts),
        )
        total_discounts_value.font = Font(bold=True)
        total_discounts_value.alignment = Alignment(
            horizontal="right", vertical="center"
        )
        total_discounts_value.fill = PatternFill(
            start_color=self.COLOR_TOTAL, end_color=self.COLOR_TOTAL, fill_type="solid"
        )
        current_row += 2

        # ============================================================
        # FINAL NET AMOUNT
        # ============================================================

        # Visual separator row
        sep_cell1 = self.ws.cell(row=current_row, column=1, value="═" * 50)
        self.ws.cell(row=current_row, column=2, value="")
        self.ws.merge_cells(f"A{current_row}:B{current_row}")
        sep_cell1.font = Font(bold=True)
        current_row += 1

        # Net amount
        net_label = self.ws.cell(
            row=current_row, column=1, value="NET AMOUNT PAYABLE"
        )
        net_label.font = Font(bold=True, size=14)
        net_label.fill = PatternFill(
            start_color=self.COLOR_FINAL, end_color=self.COLOR_FINAL, fill_type="solid"
        )

        net_value = self.ws.cell(
            row=current_row, column=2, value=self._format_currency(payroll.net_value)
        )
        net_value.font = Font(bold=True, size=14)
        net_value.alignment = Alignment(horizontal="right", vertical="center")
        net_value.fill = PatternFill(
            start_color=self.COLOR_FINAL, end_color=self.COLOR_FINAL, fill_type="solid"
        )
        current_row += 1

        # Final separator row
        sep_cell3 = self.ws.cell(row=current_row, column=1, value="═" * 50)
        self.ws.merge_cells(f"A{current_row}:B{current_row}")
        sep_cell3.font = Font(bold=True)
        current_row += 2

        # ============================================================
        # NOTES
        # ============================================================

        # Note about the advance
        if payroll.advance_value > 0:
            note_cell = self.ws.cell(
                row=current_row,
                column=1,
                value=(
                    f"An advance of "
                    f"{self._format_currency(payroll.advance_value)} was already "
                    f"paid earlier."
                ),
            )
            note_cell.font = Font(italic=True, size=10)
            self.ws.merge_cells(f"A{current_row}:B{current_row}")
            current_row += 1

        # Additional notes
        if payroll.notes:
            current_row += 1
            notes_header = self.ws.cell(row=current_row, column=1, value="Notes:")
            notes_header.font = Font(bold=True)
            current_row += 1

            notes_cell = self.ws.cell(row=current_row, column=1, value=payroll.notes)
            notes_cell.alignment = Alignment(wrap_text=True)
            self.ws.merge_cells(f"A{current_row}:B{current_row}")
            current_row += 1

        # Footer
        current_row += 2
        footer = self.ws.cell(
            row=current_row,
            column=1,
            value="Document generated automatically by the PJ Payroll System",
        )
        footer.font = Font(italic=True, size=9, color="666666")
        footer.alignment = Alignment(horizontal="center")
        self.ws.merge_cells(f"A{current_row}:B{current_row}")

        # Save into a BytesIO buffer
        excel_file = BytesIO()
        self.wb.save(excel_file)
        excel_file.seek(0)

        return excel_file

    @staticmethod
    def get_filename(payroll):
        """
        Build the Excel file name.

        Args:
            payroll: a Payroll model instance

        Returns:
            The file name, free of spaces and special characters
        """
        # Normalise the provider name (strip accents and spaces)
        provider_name = payroll.provider.name.lower()
        provider_name = unicodedata.normalize("NFKD", provider_name)
        provider_name = provider_name.encode("ascii", "ignore").decode("ascii")
        provider_name = provider_name.replace(" ", "_")

        # Normalise the month (01/2026 -> 01_2026)
        month = payroll.reference_month.replace("/", "_")

        return f"payroll_{provider_name}_{month}.xlsx"
