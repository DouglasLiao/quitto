"""
Error-handling tests for the export/report views (task T-08).

Before this task the three export/report/e-mail views had
`except Exception as e: return Response({"error": str(e)}, 500)`, with no
logging. Any unexpected failure (an AttributeError, a database driver error, a
KeyError inside `ExcelService`) was echoed back to the client — internal detail
exposed, and nothing recorded in the server log.

After T-08: only **domain** errors (`ValueError`, whose message we write
ourselves) are still returned, and they are now logged. Any other exception
propagates to `core.exceptions.custom_exception_handler`, which logs it with
`exc_info` and returns the standard envelope with no internal detail.

The HTTP status codes were **preserved** on purpose: these views return 500
today and keep returning 500. Switching to 400 (the correct status for an
invalid client payload) changes the API contract and is task T-12, which
depends on explicit approval.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from site_manage.application.commands.payroll_service import PayrollService
from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    ProviderFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db

INTERNAL_SECRET = "internal-detail-that-must-not-leak"


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def customer_admin(company):
    return UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)


@pytest.fixture
def client_admin(customer_admin):
    client = APIClient()
    client.force_authenticate(user=customer_admin)
    return client


@pytest.fixture
def payroll(company):
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))
    return PayrollService().create_payroll(
        provider_id=provider.id, reference_month="01/2026"
    )


def _assert_envelope_does_not_leak(response):
    """The body is the standard envelope and holds no internal detail."""
    assert response.status_code == 500
    assert response.data == {
        "error": {
            "code": "server_error",
            "message": "Internal error. Please try again.",
            "field_errors": {},
        }
    }
    assert INTERNAL_SECRET not in str(response.data)


# ==============================================================================
# Excel export
# ==============================================================================


def test_export_file_does_not_leak_unexpected_exception_detail(
    client_admin, payroll, monkeypatch
):
    """An unexpected ExcelService failure ⇒ a clean envelope, no `str(e)`."""
    from site_manage.application.commands import excel_service

    def explode(self, *args, **kwargs):
        raise RuntimeError(INTERNAL_SECRET)

    monkeypatch.setattr(
        excel_service.ExcelService, "generate_payroll_excel", explode
    )

    response = client_admin.get(reverse("payroll-export-file", args=[payroll.id]))

    _assert_envelope_does_not_leak(response)


def test_export_file_logs_the_unexpected_exception(
    client_admin, payroll, monkeypatch, caplog
):
    """What does not reach the client must reach the server log."""
    from site_manage.application.commands import excel_service

    def explode(self, *args, **kwargs):
        raise RuntimeError(INTERNAL_SECRET)

    monkeypatch.setattr(
        excel_service.ExcelService, "generate_payroll_excel", explode
    )

    with caplog.at_level("ERROR"):
        client_admin.get(reverse("payroll-export-file", args=[payroll.id]))

    assert any(
        "Unhandled API exception" in r.message for r in caplog.records
    ), "the exception must be logged by custom_exception_handler"


def test_export_file_of_a_missing_payroll_returns_404(client_admin):
    response = client_admin.get(reverse("payroll-export-file", args=[999999]))
    assert response.status_code == 404


def test_export_file_happy_path_unchanged(client_admin, payroll):
    """T-08 must not touch the happy path: a real XLSX, with Content-Disposition."""
    response = client_admin.get(reverse("payroll-export-file", args=[payroll.id]))

    assert response.status_code == 200
    assert response["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment; filename=" in response["Content-Disposition"]
    assert len(response.content) > 0


# ==============================================================================
# Monthly report (CSV)
# ==============================================================================


def test_monthly_report_does_not_leak_unexpected_exception_detail(
    client_admin, monkeypatch
):
    from site_manage.application.commands import report_service

    def explode(self, *args, **kwargs):
        raise RuntimeError(INTERNAL_SECRET)

    monkeypatch.setattr(
        report_service.ReportService, "generate_monthly_summary", explode
    )

    response = client_admin.get(
        reverse("payroll-monthly-report"), {"reference_month": "01/2020"}
    )

    _assert_envelope_does_not_leak(response)


def test_monthly_report_still_returns_the_domain_message(client_admin):
    """
    A domain error (a `ValueError` from ReportService) still reaches the
    client: the message is ours, not internal detail. Status 500 preserved.
    """
    response = client_admin.get(
        reverse("payroll-monthly-report"), {"reference_month": "invalid-month"}
    )

    assert response.status_code == 500
    assert "Invalid date format" in str(response.data)


def test_monthly_report_rejects_a_month_that_has_not_ended(
    client_admin,
):
    from django.utils import timezone

    current_month = timezone.localdate().strftime("%m/%Y")
    response = client_admin.get(
        reverse("payroll-monthly-report"), {"reference_month": current_month}
    )

    assert response.status_code == 500
    assert "months that have ended" in str(response.data)


def test_monthly_report_requires_reference_month(client_admin):
    response = client_admin.get(reverse("payroll-monthly-report"))
    assert response.status_code == 400


# ==============================================================================
# Report by e-mail
# ==============================================================================


def test_email_report_does_not_leak_unexpected_exception_detail(
    client_admin, monkeypatch
):
    from site_manage.application.commands import report_service

    def explode(self, *args, **kwargs):
        raise RuntimeError(INTERNAL_SECRET)

    monkeypatch.setattr(
        report_service.ReportService, "generate_monthly_summary", explode
    )

    response = client_admin.post(
        reverse("payroll-email-report"),
        {"reference_month": "01/2020", "email": "target@example.com"},
        format="json",
    )

    _assert_envelope_does_not_leak(response)


def test_email_report_requires_month_and_email(client_admin):
    response = client_admin.post(
        reverse("payroll-email-report"), {}, format="json"
    )
    assert response.status_code == 400
