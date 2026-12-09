"""
T-20: characterization of the shared currency formatter used by the exports.

Before T-20 there were three hand-rolled formatters:

- `CsvService._format_currency`   -> "1.234,56"
- `ExcelService._format_currency` -> "R$ 1.234,56"
- `ReportService` (inline)        -> "1234,56"  (no thousands separator)

The legacy implementations are reproduced verbatim below as oracles, so the
tests prove that `format_brl` returns exactly what each of them returned, for a
spread of amounts - not just a couple of hand-picked examples.
"""

from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest import mock

import pytest
from openpyxl import load_workbook

from site_manage.application.reports._formatting import format_brl
from site_manage.application.reports.csv_service import CsvService
from site_manage.application.reports.excel_service import ExcelService
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.application.reports.report_service import ReportService
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
)

# ── Legacy oracles (copied from the code as it was before T-20) ──────────────


def _legacy_csv(value):
    if value is None:
        return "0,00"
    float_value = float(value)
    return f"{float_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _legacy_excel(value):
    if value is None:
        return "R$ 0,00"
    float_value = float(value)
    return (
        f"R$ {float_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )


def _legacy_report(value):
    return f"{value:.2f}".replace(".", ",")


AMOUNTS = [
    Decimal("0"),
    Decimal("0.00"),
    Decimal("0.01"),
    Decimal("0.10"),
    Decimal("4.60"),
    Decimal("999.99"),
    Decimal("1000.00"),
    Decimal("1234.56"),
    Decimal("12345.67"),
    Decimal("100000.00"),
    Decimal("1234567.89"),
    Decimal("99999999.99"),  # the largest DecimalField(10, 2)
]


@pytest.mark.parametrize("amount", AMOUNTS)
def test_matches_the_legacy_csv_formatter(amount):
    assert format_brl(amount) == _legacy_csv(amount)


@pytest.mark.parametrize("amount", AMOUNTS)
def test_matches_the_legacy_excel_formatter(amount):
    assert format_brl(amount, with_symbol=True) == _legacy_excel(amount)


@pytest.mark.parametrize("amount", AMOUNTS)
def test_matches_the_legacy_report_formatter(amount):
    assert format_brl(amount, group_thousands=False) == _legacy_report(amount)


def test_none_is_rendered_as_zero():
    assert format_brl(None) == _legacy_csv(None) == "0,00"
    assert format_brl(None, with_symbol=True) == _legacy_excel(None) == "R$ 0,00"


def test_services_delegate_to_the_shared_formatter():
    assert CsvService._format_currency(Decimal("1234.56")) == "1.234,56"
    assert ExcelService._format_currency(Decimal("1234.56")) == "R$ 1.234,56"


# ── End-to-end: the exports still render the same strings ────────────────────


@pytest.fixture
def payroll(db):
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    provider = ProviderFactory(company=company, monthly_value=Decimal("12345.67"))
    return PayrollService(company=provider.company).create_payroll(
        provider_id=provider.id, reference_month="01/2025"
    )


def test_csv_export_renders_amounts_with_thousands_separator(payroll):
    csv_text = CsvService().generate_payroll_csv(payroll).decode("utf-8-sig")

    assert csv_text.startswith("sep=;")
    assert f"Monthly Base Salary:;{_legacy_csv(payroll.base_value)}" in csv_text
    assert f"NET AMOUNT PAYABLE;{_legacy_csv(payroll.net_value)}" in csv_text


def test_excel_export_renders_amounts_with_the_currency_symbol(payroll):
    workbook = load_workbook(
        BytesIO(ExcelService().generate_payroll_excel(payroll).getvalue())
    )
    values = {
        cell.value
        for row in workbook.active.iter_rows()
        for cell in row
        if isinstance(cell.value, str)
    }

    assert _legacy_excel(payroll.base_value) in values
    assert _legacy_excel(payroll.net_value) in values


def test_monthly_report_renders_amounts_without_thousands_separator(payroll):
    with mock.patch(
        "site_manage.application.reports.report_service.timezone.localdate",
        return_value=date(2025, 3, 15),
    ):
        report = ReportService().generate_monthly_summary(
            company_id=payroll.provider.company_id, reference_month="01/2025"
        )
    lines = report.getvalue().decode("utf-8-sig").splitlines()

    row = next(line for line in lines if line.startswith(payroll.provider.name))
    totals = next(line for line in lines if line.startswith("TOTALS"))
    expected = ";".join(
        _legacy_report(v)
        for v in (
            payroll.base_value,
            payroll.total_earnings,
            payroll.total_discounts,
            payroll.net_value,
        )
    )
    assert expected in row
    assert expected in totals
    # "12345,67", never "12.345,67": the report keeps its original layout.
    assert "12345,67" in row
