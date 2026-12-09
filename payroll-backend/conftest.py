"""
Root pytest configuration.

Seeds Faker deterministically so factory-generated data is reproducible, and
exposes the factory-boy factories as convenience fixtures.
"""

import pytest
from faker import Faker

from testing.factories import (
    CompanyFactory,
    ProviderFactory,
    SubscriptionFactory,
    UserFactory,
)


@pytest.fixture(autouse=True)
def _seed_faker():
    """Deterministic fake data across the whole session."""
    Faker.seed(12345)


@pytest.fixture
def company_factory():
    return CompanyFactory


@pytest.fixture
def user_factory():
    return UserFactory


@pytest.fixture
def provider_factory():
    return ProviderFactory


@pytest.fixture
def subscription_factory():
    return SubscriptionFactory
