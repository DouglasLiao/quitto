"""
factory-boy factories backed by Faker for the test suite.

These build valid, persisted model instances with realistic (pt-BR) fake data,
so tests don't hand-roll fixtures. Faker is seeded deterministically in
conftest.py, so generated values are reproducible across runs.

Usage:
    from testing.factories import CompanyFactory, ProviderFactory

    @pytest.mark.django_db
    def test_x():
        provider = ProviderFactory(monthly_value=Decimal("4000.00"))
"""

from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from site_manage.models import PayrollConfiguration, Provider
from users.models import Company, PlanType, Subscription, User, UserRole


class CompanyFactory(DjangoModelFactory):
    class Meta:
        model = Company

    name = factory.Faker("company", locale="pt_BR")
    # 14-digit numeric CNPJ, unique per instance.
    cnpj = factory.Sequence(lambda n: f"{n:014d}")
    email = factory.Sequence(lambda n: f"company{n}@example.com")
    phone = factory.Faker("msisdn")
    is_active = True


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@example.com")
    first_name = factory.Faker("first_name", locale="pt_BR")
    last_name = factory.Faker("last_name", locale="pt_BR")
    role = UserRole.CUSTOMER_ADMIN
    company = factory.SubFactory(CompanyFactory)

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        # Hash the password instead of storing it raw.
        self.set_password(extracted or "testpass123")
        if create:
            self.save()


class SuperAdminFactory(UserFactory):
    role = UserRole.SUPER_ADMIN
    company = None
    is_staff = True
    is_superuser = True


class SubscriptionFactory(DjangoModelFactory):
    class Meta:
        model = Subscription

    company = factory.SubFactory(CompanyFactory)
    plan_type = PlanType.TRIAL
    max_providers = 5
    price = Decimal("0.00")
    start_date = factory.LazyFunction(lambda: timezone.now().date())
    end_date = None
    is_active = True


class PayrollConfigurationFactory(DjangoModelFactory):
    class Meta:
        model = PayrollConfiguration

    company = factory.SubFactory(CompanyFactory)


class ProviderFactory(DjangoModelFactory):
    class Meta:
        model = Provider

    company = factory.SubFactory(CompanyFactory)
    name = factory.Faker("name", locale="pt_BR")
    role = factory.Faker("job", locale="pt_BR")
    monthly_value = Decimal("5000.00")
    monthly_hours = 220
    advance_enabled = True
    vt_enabled = False
    vt_fare = Decimal("4.60")
