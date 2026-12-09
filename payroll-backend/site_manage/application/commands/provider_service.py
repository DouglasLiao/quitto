"""
Provider write-side rules.

These used to live in `site_manage/api/views.py`: the plan-limit check inside
`perform_create`, and a bulk `UPDATE` inside `ProviderBulkVTFareAPIView`. The
views now only translate HTTP to these calls and the errors back to HTTP.
"""

import logging
from decimal import Decimal

from django.db import transaction

from site_manage.application.queries.selectors import (
    provider_count_for_company,
    provider_list_for_user,
)
from site_manage.domain.exceptions import ProviderLimitReachedError
from site_manage.infrastructure.models import Provider
from users.application.queries.selectors import subscription_can_add_provider
from users.models import Company

logger = logging.getLogger(__name__)


class ProviderService:
    @staticmethod
    @transaction.atomic
    def create_provider(*, company, data: dict) -> Provider:
        """
        Create a provider for `company`, within the plan's limit.

        Args:
            company: the tenant (`users.Company`) the provider joins.
            data: validated provider fields (`ProviderSerializer`).

        Raises:
            ProviderLimitReachedError: when the plan cannot take another one.

        `data` is persisted as given, like `ModelSerializer.create` would: if
        `ProviderSerializer` ever needs custom creation (nested or m2m fields),
        it moves here.
        """
        # Lock the company row: two concurrent creations would otherwise both
        # see "4 of 5" and end at 6 of 5.
        Company.objects.select_for_update().filter(pk=company.pk).first()
        # T-11: `Provider` belongs to this app, so the count is taken here and
        # injected into the `users` selector (site_manage -> users only).
        if not subscription_can_add_provider(
            company=company,
            current_provider_count=provider_count_for_company(company_id=company.id),
        ):
            raise ProviderLimitReachedError(f"company {company.pk}")
        return Provider.objects.create(company=company, **data)

    @staticmethod
    @transaction.atomic
    def bulk_update_vt_fare(*, user, fare: Decimal) -> int:
        """
        Set the transport voucher fare of every provider in the user's scope
        that receives the voucher (`vt_enabled=True`).

        Returns:
            How many providers were updated.
        """
        updated = (
            provider_list_for_user(user=user)
            .filter(vt_enabled=True)
            .update(vt_fare=fare)
        )
        logger.info("[ProviderService] VT fare set to %s on %s providers", fare, updated)
        return updated
