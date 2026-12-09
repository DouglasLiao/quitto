"""
Performance and contract tests for /users/companies/ (task T-16).

Verifies that listing companies uses SQL annotations + select_related rather
than N+1 SerializerMethodField queries, keeping query count <= 4 regardless of
the number of rows while preserving exact admin_count, provider_count, and
subscription_end_date values.
"""

from datetime import date

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from testing.factories import (
    CompanyFactory,
    ProviderFactory,
    SubscriptionFactory,
    SuperAdminFactory,
    UserFactory,
)
from users.models import UserRole

pytestmark = pytest.mark.django_db


def _seed_companies(count: int):
    companies = []
    for i in range(count):
        company = CompanyFactory(name=f"Perf Company {i:03d}")
        UserFactory(company=company, role=UserRole.CUSTOMER_ADMIN)
        UserFactory(company=company, role=UserRole.PROVIDER)
        ProviderFactory(company=company)
        if i % 2 == 0:
            SubscriptionFactory(company=company, end_date=date(2027, 1, 15))
        companies.append(company)
    return companies


@pytest.fixture
def super_admin_client():
    admin = SuperAdminFactory()
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


def test_company_list_query_count_is_constant_for_10_and_50_rows(
    super_admin_client, django_assert_num_queries
):
    _seed_companies(10)
    with django_assert_num_queries(2):
        res_10 = super_admin_client.get(reverse("company-list"), {"page_size": 50})
    assert res_10.status_code == 200
    assert res_10.data["count"] >= 10

    _seed_companies(40)
    with django_assert_num_queries(2):
        res_50 = super_admin_client.get(reverse("company-list"), {"page_size": 100})
    assert res_50.status_code == 200
    assert res_50.data["count"] >= 50


def test_company_list_annotated_counts_and_subscription_match_exact_values(
    super_admin_client,
):
    company_with_sub = CompanyFactory(name="Annotated Alpha")
    UserFactory(company=company_with_sub, role=UserRole.CUSTOMER_ADMIN)
    UserFactory(company=company_with_sub, role=UserRole.CUSTOMER_ADMIN)
    UserFactory(company=company_with_sub, role=UserRole.PROVIDER)
    ProviderFactory(company=company_with_sub)
    ProviderFactory(company=company_with_sub)
    ProviderFactory(company=company_with_sub)
    SubscriptionFactory(company=company_with_sub, end_date=date(2027, 6, 30))

    company_no_sub = CompanyFactory(name="Annotated Beta")
    UserFactory(company=company_no_sub, role=UserRole.PROVIDER)

    res = super_admin_client.get(reverse("company-list"), {"page_size": 50})
    assert res.status_code == 200

    by_id = {row["id"]: row for row in res.data["results"]}

    alpha = by_id[company_with_sub.id]
    assert alpha["admin_count"] == 2
    assert alpha["provider_count"] == 3
    assert str(alpha["subscription_end_date"]) == "2027-06-30"

    beta = by_id[company_no_sub.id]
    assert beta["admin_count"] == 0
    assert beta["provider_count"] == 0
    assert beta["subscription_end_date"] is None
