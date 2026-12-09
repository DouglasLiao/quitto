"""
Characterization tests for shared currency formatting and export services (T-20).
"""

from decimal import Decimal

import pytest

from site_manage.application.commands._formatting import format_brl
from site_manage.application.commands.csv_service import CsvService
from site_manage.application.commands.excel_service import ExcelService
from site_manage.application.commands.payroll_service import PayrollService
from site_manage.application.commands.report_service import ReportService
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
)


def test_format_brl_without_and_with_symbol():
    assert format_brl(None) == "0,00"
    assert format_brl(None, with_symbol=True) == "R$ 0,00"
    assert format_brl(Decimal("1234.56")) == "1.234,56"
    assert format_brl(Decimal("1234.56"), with_symbol=True) == "R$ 1.234,56"


@pytest.mark.django_db
def test_csv_excel_and_report_services_preserve_output():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))
    payroll = PayrollService().create_payroll(
        provider_id=provider.id, reference_month="01/2025"
    )

    csv_buf = CsvService().generate_payroll_csv(payroll)
    csv_text = csv_buf.getvalue()
    assert "sep=;" in csv_text
    assert "5.000,00" in csv_text

    xlsx_buf = ExcelService().generate_payroll_excel(payroll)
    assert len(xlsx_buf.getvalue()) > 0

    report_buf = ReportService().generate_monthly_summary(
        company_id=company.id, reference_month="01/2025"
    )
    report_text = report_buf.getvalue()
    assert provider.name in report_text
