"""
Root pytest configuration.

Seeds Faker deterministically so factory-generated data is reproducible, and
exposes the factory-boy factories as convenience fixtures.
"""

import pytest
from faker import Faker


@pytest.fixture(autouse=True)
def _seed_faker():
    """Deterministic fake data across the whole session."""
    Faker.seed(12345)


@pytest.fixture
def company_factory():
    from testing.factories import CompanyFactory

    return CompanyFactory


@pytest.fixture
def user_factory():
    from testing.factories import UserFactory

    return UserFactory


@pytest.fixture
def provider_factory():
    from testing.factories import ProviderFactory

    return ProviderFactory


@pytest.fixture
def subscription_factory():
    from testing.factories import SubscriptionFactory

    return SubscriptionFactory
