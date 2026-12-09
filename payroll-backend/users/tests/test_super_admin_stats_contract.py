"""
CONTRACT tests for `/users/super-admin/stats/` and for the per-subscription
provider limit (task T-11).

Written **before** breaking the circular dependency between `users` and
`site_manage`, and run again unchanged afterwards. If the 5 keys and their
values stay identical, the dependency inversion changed no behaviour.

What T-11 undoes
----------------
`users/integration.py` imported `site_manage.integration` **inside the
function**, a defensive late import to escape the cycle between the two apps.
The same happened in practice in `users/application/queries/selectors.py`,
which imported from both `integration` modules.

After T-11, the application and domain layers of `users` depend on
`site_manage` nowhere at all: the provider total is **injected** by whoever
composes the response (the API layer), which is the only legitimate place to
know both domains.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from testing.factories import (
    CompanyFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)
from users.models import PlanType, UserRole

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_super_admin():
    user = UserFactory(role=UserRole.SUPER_ADMIN, company=None, is_staff=True)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def scenario():
    """
    A deterministic scenario. `Subscription.company` is a OneToOne, so each
    subscription needs its own company.

    * 5 companies; only C is inactive ⇒ `pending_approvals == 1`;
    * 4 providers in total (3 in A, 1 in B);
    * subscriptions: A (R$ 100, future, active) and B (R$ 250, future, active)
      count ⇒ `active_subscriptions == 2` and `mrr == 350`;
      D (expired) and E (inactive) do not count.
    """
    today = timezone.now().date()
    future = today + timedelta(days=30)
    past = today - timedelta(days=1)

    a = CompanyFactory(name="Company A", is_active=True)
    b = CompanyFactory(name="Company B", is_active=True)
    c = CompanyFactory(name="Company C Pending", is_active=False)
    d = CompanyFactory(name="Company D Expired", is_active=True)
    e = CompanyFactory(name="Company E Inactive", is_active=True)

    ProviderFactory.create_batch(3, company=a)
    ProviderFactory(company=b)

    SubscriptionFactory(
        company=a,
        price=Decimal("100.00"),
        end_date=future,
        is_active=True,
        plan_type=PlanType.TRIAL,
    )
    SubscriptionFactory(
        company=b, price=Decimal("250.00"), end_date=future, is_active=True
    )
    SubscriptionFactory(
        company=d, price=Decimal("999.00"), end_date=past, is_active=True
    )
    SubscriptionFactory(
        company=e, price=Decimal("777.00"), end_date=future, is_active=False
    )

    return {"a": a, "b": b, "c": c, "d": d, "e": e}


# ==============================================================================
# The endpoint contract
# ==============================================================================


def test_stats_returns_exactly_the_five_keys(api_super_admin, scenario):
    response = api_super_admin.get(reverse("super-admin-stats"))

    assert response.status_code == 200
    assert set(response.data) == {
        "total_companies",
        "total_providers",
        "active_subscriptions",
        "mrr",
        "pending_approvals",
    }


def test_stats_returns_the_correct_values(api_super_admin, scenario):
    response = api_super_admin.get(reverse("super-admin-stats"))
    data_in = response.data

    assert data_in["total_companies"] == 5
    assert data_in["total_providers"] == 4
    assert data_in["active_subscriptions"] == 2
    assert Decimal(str(data_in["mrr"])) == Decimal("350.00")
    assert data_in["pending_approvals"] == 1


def test_stats_counts_providers_from_every_company(api_super_admin, scenario):
    """
    `total_providers` is global and comes from `site_manage` — exactly the
    datum that forced `users` to call `site_manage`.
    """
    ProviderFactory.create_batch(2, company=scenario["b"])

    response = api_super_admin.get(reverse("super-admin-stats"))

    assert response.data["total_providers"] == 6


def test_stats_with_an_empty_database_returns_zeros(api_super_admin):
    response = api_super_admin.get(reverse("super-admin-stats"))

    assert response.status_code == 200
    assert response.data["total_providers"] == 0
    assert response.data["active_subscriptions"] == 0
    assert Decimal(str(response.data["mrr"])) == Decimal("0.00")
    assert response.data["pending_approvals"] == 0


def test_stats_does_not_count_an_expired_subscription(api_super_admin):
    company = CompanyFactory(is_active=True)
    SubscriptionFactory(
        company=company,
        price=Decimal("500.00"),
        end_date=timezone.now().date() - timedelta(days=1),
        is_active=True,
    )

    response = api_super_admin.get(reverse("super-admin-stats"))

    assert response.data["active_subscriptions"] == 0
    assert Decimal(str(response.data["mrr"])) == Decimal("0.00")


def test_stats_does_not_count_an_inactive_subscription(api_super_admin):
    company = CompanyFactory(is_active=True)
    SubscriptionFactory(
        company=company,
        price=Decimal("500.00"),
        end_date=timezone.now().date() + timedelta(days=30),
        is_active=False,
    )

    response = api_super_admin.get(reverse("super-admin-stats"))

    assert response.data["active_subscriptions"] == 0


# ==============================================================================
# Permissions
# ==============================================================================


def test_customer_admin_cannot_reach_stats():
    user = UserFactory(role=UserRole.CUSTOMER_ADMIN, company=CompanyFactory())
    client = APIClient()
    client.force_authenticate(user=user)

    assert client.get(reverse("super-admin-stats")).status_code == 403


def test_an_anonymous_user_cannot_reach_stats():
    response = APIClient().get(reverse("super-admin-stats"))
    assert response.status_code in (401, 403)


# ==============================================================================
# Per-subscription provider limit
# ==============================================================================
#
# The other place where `users` queried `site_manage`: to find out how many
# providers the company already has, and compare that with the plan's
# `max_providers`.


@pytest.fixture
def company_with_limit():
    company = CompanyFactory(is_active=True)
    SubscriptionFactory(
        company=company,
        max_providers=2,
        is_active=True,
        end_date=timezone.now().date() + timedelta(days=30),
    )
    return company


@pytest.fixture
def api_customer_admin(company_with_limit):
    user = UserFactory(role=UserRole.CUSTOMER_ADMIN, company=company_with_limit)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _provider_payload(name):
    return {
        "name": name,
        "role": "Developer",
        "monthly_value": "5000.00",
        "monthly_hours": 220,
    }


def test_creating_a_provider_within_the_limit_returns_201(api_customer_admin):
    response = api_customer_admin.post(
        reverse("provider-list-create"), _provider_payload("First"), format="json"
    )

    assert response.status_code == 201
    assert response.data["name"] == "First"


def test_creating_a_provider_above_the_limit_returns_400(
    api_customer_admin, company_with_limit
):
    ProviderFactory.create_batch(2, company=company_with_limit)  # limit = 2

    response = api_customer_admin.post(
        reverse("provider-list-create"), _provider_payload("Third"), format="json"
    )

    assert response.status_code == 400
    assert "Provider limit reached" in response.data["detail"]


def test_creating_a_provider_exactly_at_the_limit_is_blocked(
    api_customer_admin, company_with_limit
):
    """Limit of 2, 2 already exist: the next creation is refused."""
    ProviderFactory.create_batch(2, company=company_with_limit)

    response = api_customer_admin.post(
        reverse("provider-list-create"), _provider_payload("Surplus"), format="json"
    )

    assert response.status_code == 400


def test_a_company_without_a_subscription_cannot_create_a_provider():
    company = CompanyFactory(is_active=True)  # without a Subscription
    user = UserFactory(role=UserRole.CUSTOMER_ADMIN, company=company)
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.post(
        reverse("provider-list-create"), _provider_payload("No Plan"), format="json"
    )

    assert response.status_code == 400
    assert "Provider limit reached" in response.data["detail"]


def test_the_created_provider_belongs_to_the_admins_company(
    api_customer_admin, company_with_limit
):
    response = api_customer_admin.post(
        reverse("provider-list-create"), _provider_payload("Of The Company"), format="json"
    )

    assert response.status_code == 201
    from site_manage.infrastructure.models import Provider

    assert (
        Provider.objects.get(name="Of The Company").company_id
        == company_with_limit.id
    )


def test_an_invalid_payload_returns_400_before_the_limit_check(api_customer_admin):
    response = api_customer_admin.post(
        reverse("provider-list-create"), {"role": "no name"}, format="json"
    )

    assert response.status_code == 400
    assert "name" in response.data


# ==============================================================================
# Architectural locks (T-11)
# ==============================================================================
#
# The check runs over the AST — only real `import` statements count. Searching
# for the string "site_manage" in the module text would false-positive on the
# very comments and docstrings that explain this decision.


def _imported_modules(module):
    """Every module imported by `module`, in any scope."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(module))
    found = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)

    return found


def _late_imports(module):
    """Imports declared inside functions — the pattern T-11 eliminates."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(module))
    late = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                late += [a.name for a in inner.names]
            elif isinstance(inner, ast.ImportFrom) and inner.module:
                late.append(inner.module)

    return late


def test_users_integration_does_not_import_site_manage():
    """
    `users/integration.py` must not depend on `site_manage` again — neither at
    the top, nor (as it used to) inside the function, to escape the cycle.
    """
    import users.integration as mod

    imported = _imported_modules(mod)

    assert not any(m.startswith("site_manage") for m in imported), (
        f"users/integration.py imports site_manage again: {imported}"
    )


def test_users_integration_has_no_late_import_at_all():
    import users.integration as mod

    assert _late_imports(mod) == []


def test_the_inner_layers_of_users_do_not_import_site_manage():
    """
    The application and domain layers of `users` do not know `site_manage`.
    Only the API layer composes the two domains, and it does so through the
    `integration` interface.
    """
    import users.application.commands.user_service as user_service
    import users.application.queries.selectors as selectors
    import users.integration as integration

    for module in (selectors, user_service, integration):
        offenders = [
            m for m in _imported_modules(module) if m.startswith("site_manage")
        ]
        assert offenders == [], (
            f"{module.__name__} depends on site_manage again: {offenders}"
        )


def test_the_inner_layers_of_users_have_no_late_import():
    import users.application.queries.selectors as selectors

    assert _late_imports(selectors) == []


def test_the_users_api_composes_through_the_integration_interface():
    """
    The remaining access to `site_manage` is at the top of
    `users/api/views.py` and goes through the `integration` module, which is
    the agreed public interface — not through the other app's models or
    selectors.
    """
    import users.api.views as views

    from_site_manage = [
        m for m in _imported_modules(views) if m.startswith("site_manage")
    ]

    assert "site_manage.integration" in from_site_manage
    assert all(
        m
        in {
            "site_manage.integration",
            "site_manage.api.serializers",
            "site_manage.application.queries.selectors",
            "site_manage.infrastructure.pagination",
        }
        for m in from_site_manage
    ), from_site_manage
