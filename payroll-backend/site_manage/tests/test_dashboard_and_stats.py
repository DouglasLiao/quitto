"""
Tests for PayrollStatsAPIView and DashboardView selectors (task T-17).

Verifies that:
- GET /payrolls/stats/ runs in a single conditional-aggregation query and
  returns exact total/draft/paid counts.
- GET /dashboard/ delegates aggregation to selectors and preserves the exact
  stats, monthly_aggregation, trends, and recent_activity contract.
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


@pytest.fixture
def company():
    company = CompanyFactory()
    PayrollConfigurationFactory(company=company)
    return company


@pytest.fixture
def admin_client(company):
    admin = UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


def test_payroll_stats_uses_single_query_and_returns_exact_counts(
    admin_client, company, django_assert_num_queries
):
    provider = ProviderFactory(company=company, monthly_value=Decimal("4000.00"))
    service = PayrollService(company=provider.company)
    service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    closed = service.create_payroll(provider_id=provider.id, reference_month="02/2026")
    service.close_payroll(closed.id)
    paid = service.create_payroll(provider_id=provider.id, reference_month="03/2026")
    service.close_payroll(paid.id)
    service.mark_as_paid(paid.id)

    with django_assert_num_queries(1):
        res = admin_client.get(reverse("payroll-stats"))

    assert res.status_code == 200
    assert res.data == {"total": 3, "draft": 1, "paid": 1}


def test_dashboard_overview_query_count_and_contract(
    admin_client, company, django_assert_num_queries
):
    provider = ProviderFactory(company=company, monthly_value=Decimal("5000.00"))
    service = PayrollService(company=provider.company)
    service.create_payroll(provider_id=provider.id, reference_month="01/2026")
    paid = service.create_payroll(provider_id=provider.id, reference_month="02/2026")
    service.close_payroll(paid.id)
    service.mark_as_paid(paid.id)

    with django_assert_num_queries(4):
        res = admin_client.get(reverse("dashboard"), {"period": "all"})

    assert res.status_code == 200
    assert set(res.data.keys()) == {
        "stats",
        "monthly_aggregation",
        "trends",
        "recent_activity",
    }
    assert res.data["stats"]["total_providers"] == 1
    assert res.data["stats"]["payrolls"] == {
        "total": 2,
        "draft": 1,
        "closed": 0,
        "paid": 1,
    }
    assert "01/2026" in res.data["monthly_aggregation"]
    assert "02/2026" in res.data["monthly_aggregation"]
    assert len(res.data["recent_activity"]) == 2
