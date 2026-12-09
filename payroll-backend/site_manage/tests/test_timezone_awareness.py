"""
Task T-09 tests: timezone-sensitive dates.

The project runs with `USE_TZ = True` and `TIME_ZONE = "America/Sao_Paulo"`
(UTC−3), but the container runs in UTC. Two places used `datetime.now()`,
which returns the **process-local** time (UTC) and ignores Django's timezone:

* `site_manage/api/views.py` — `end = datetime.now().date()`, the upper bound
  of the dashboard window;
* `report_service.generate_monthly_summary` — `now = datetime.now()`, which
  decides whether a month "has already ended" and a report may be generated.

Between 00:00 and 03:00 UTC both computed **one day more** than the Brazilian
local date. At a month boundary that released the report of a month which, in
São Paulo, had not finished yet.

The technique here is to freeze `django.utils.timezone.now` at an instant
chosen precisely inside that window: 01:30 UTC on 1 January 2026, when in
São Paulo it is still 22:30 on 31 December 2025.
"""

from datetime import date, datetime, timezone as dt_timezone

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from testing.factories import (
    CompanyFactory,
    PayrollConfigurationFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db

# 01:30 UTC on 01/01/2026 == 22:30 on 31/12/2025 in America/Sao_Paulo (UTC−3).
UTC_INSTANT = datetime(2026, 1, 1, 1, 30, tzinfo=dt_timezone.utc)
UTC_DATE = date(2026, 1, 1)
LOCAL_BR_DATE = date(2025, 12, 31)


@pytest.fixture
def frozen_time(monkeypatch):
    """Freeze `timezone.now()` at the critical year-boundary instant."""
    monkeypatch.setattr(timezone, "now", lambda: UTC_INSTANT)
    return UTC_INSTANT


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def client_admin(company):
    user = UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


# ==============================================================================
# The test's premise
# ==============================================================================


def test_the_chosen_instant_really_separates_utc_from_sao_paulo(frozen_time):
    """Without that difference, nothing here would prove anything."""
    assert timezone.localdate() == LOCAL_BR_DATE
    assert timezone.now().date() == UTC_DATE
    assert timezone.localdate() != timezone.now().date()


# ==============================================================================
# Dashboard — the upper bound of the window
# ==============================================================================


def test_the_dashboard_uses_the_local_date_as_the_end_of_the_period(
    client_admin, frozen_time
):
    """
    With a 7-day period at the frozen instant, the local window runs from
    24/12/2025 to 31/12/2025. The most recent month in the aggregation is
    therefore 12/2025 — and **not** 01/2026, which is what the UTC date would
    produce.
    """
    response = client_admin.get(reverse("dashboard"), {"period": "7d"})

    assert response.status_code == 200
    months = list(response.data["monthly_aggregation"].keys())

    assert "01/2026" not in months, (
        "January 2026 must not enter the window: in São Paulo it is still 31/12/2025"
    )


def test_a_seven_day_dashboard_period_stays_inside_december(
    client_admin, frozen_time
):
    """
    `period=7d` covers 24/12 to 31/12: December only. If the code used the UTC
    date (01/01/2026), the window would end in January and include 01/2026.
    """
    response = client_admin.get(reverse("dashboard"), {"period": "7d"})

    months = set(response.data["monthly_aggregation"].keys())
    assert months <= {"12/2025"}


def test_the_dashboard_honours_explicit_start_date_and_end_date(
    client_admin, frozen_time
):
    """Explicit client dates still take precedence (unchanged)."""
    response = client_admin.get(
        reverse("dashboard"),
        {"start_date": "2026-01-01", "end_date": "2026-03-31"},
    )

    assert response.status_code == 200
    months = set(response.data["monthly_aggregation"].keys())
    assert months <= {"01/2026", "02/2026", "03/2026"}


def test_the_dashboard_rejects_an_invalid_date_format(client_admin):
    response = client_admin.get(
        reverse("dashboard"), {"start_date": "01-01-2026", "end_date": "x"}
    )
    assert response.status_code == 400


# ==============================================================================
# Monthly report — "has the month already ended?"
# ==============================================================================


def test_a_december_report_is_refused_while_december_has_not_ended(
    company, frozen_time
):
    """
    The concrete case behind the fix: 22:30 on 31/12/2025 in São Paulo.
    December **has not ended yet**, so the 12/2025 report must be refused.

    With `datetime.now()` (UTC = 01/01/2026) the code released the report of a
    month still in progress, with incomplete data.
    """
    from site_manage.application.commands.report_service import ReportService

    with pytest.raises(ValueError, match="months that have ended"):
        ReportService().generate_monthly_summary(
            company_id=company.id, reference_month="12/2025"
        )


def test_a_report_for_a_clearly_finished_month_is_still_allowed(
    company, frozen_time
):
    """The fix must not block the legitimate path."""
    from site_manage.application.commands.report_service import ReportService

    content = ReportService().generate_monthly_summary(
        company_id=company.id, reference_month="11/2025"
    )

    assert content is not None
    assert content.getvalue() != ""


def test_a_report_for_a_future_month_is_refused(company, frozen_time):
    from site_manage.application.commands.report_service import ReportService

    with pytest.raises(ValueError, match="months that have ended"):
        ReportService().generate_monthly_summary(
            company_id=company.id, reference_month="06/2026"
        )


def test_the_report_rejects_an_invalid_format(company):
    from site_manage.application.commands.report_service import ReportService

    with pytest.raises(ValueError, match="Invalid date format"):
        ReportService().generate_monthly_summary(
            company_id=company.id, reference_month="2025-11"
        )


def test_the_report_requires_a_reference_month(company):
    from site_manage.application.commands.report_service import ReportService

    with pytest.raises(ValueError, match="was not provided"):
        ReportService().generate_monthly_summary(
            company_id=company.id, reference_month=""
        )


# ==============================================================================
# No naive date is left in production code
# ==============================================================================


def test_no_naive_datetime_now_in_production_code():
    """
    A lock against the regression: `datetime.now()` must not come back. With
    `USE_TZ=True`, the right calls are `timezone.now()`, `timezone.localtime()`
    or `timezone.localdate()`.

    The scan ignores comments (which quote the old call on purpose), tests and
    migrations.
    """
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    pattern = re.compile(r"(?<![\w.])datetime\.now\s*\(")
    offenders = []

    for path in root.rglob("*.py"):
        if any(
            part in ("migrations", "tests", "testing", "__pycache__", "venv")
            for part in path.parts
        ):
            continue
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if line.lstrip().startswith("#"):
                continue
            if pattern.search(line):
                offenders.append(f"{path.relative_to(root)}:{number}")

    assert offenders == [], f"naive datetime.now() found at: {offenders}"
