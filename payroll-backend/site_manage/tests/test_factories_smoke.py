"""
Smoke tests for the factory-boy + Faker test infrastructure.

These verify factories build valid, persisted rows against the (ephemeral,
per-run) test database — proving the whole pytest-django + Faker + Postgres
test pipeline works end to end.
"""

from decimal import Decimal

import pytest

from testing.factories import (
    CompanyFactory,
    ProviderFactory,
    SubscriptionFactory,
    SuperAdminFactory,
    UserFactory,
)


@pytest.mark.django_db
class TestFactoriesSmoke:
    def test_company_factory_persists_with_unique_cnpj(self):
        a = CompanyFactory()
        b = CompanyFactory()
        assert a.pk and b.pk
        assert a.cnpj != b.cnpj

    def test_provider_belongs_to_a_company(self):
        provider = ProviderFactory(monthly_value=Decimal("4000.00"))
        assert provider.company_id is not None
        assert provider.monthly_hours == 220
        assert provider.monthly_value == Decimal("4000.00")

    def test_user_password_is_hashed(self):
        user = UserFactory(password="secret123")
        assert user.check_password("secret123")
        assert user.password != "secret123"

    def test_super_admin_has_no_company(self):
        admin = SuperAdminFactory()
        assert admin.company is None
        assert admin.is_superuser is True

    def test_subscription_is_one_per_company(self):
        sub = SubscriptionFactory()
        assert sub.company.subscription == sub


@pytest.mark.django_db
def test_factory_fixtures_are_available(provider_factory):
    """The conftest fixtures resolve to the factory classes."""
    provider = provider_factory(vt_enabled=True)
    assert provider.vt_enabled is True
