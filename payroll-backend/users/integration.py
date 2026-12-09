"""
users/integration.py - the `users` app's public interface for other apps.

T-11: this module does **not** import `site_manage`. It used to do
`from site_manage.integration import get_total_providers_for_super_admin`
**inside the function**, a defensive late import to dodge the cycle between the
two apps.

The inversion: the provider total is `site_manage` data, so whoever composes
the response (the API layer, the one place that legitimately knows both
domains) passes the number in. `users` no longer queries `site_manage`.
"""

from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from users.models import Company, Subscription


def get_super_admin_stats_integration(*, total_providers: int) -> dict:
    """
    Platform-wide statistics, read from the `users` domain.

    Args:
        total_providers: the platform's provider total. This is `site_manage`
            data and comes in **injected** - see
            `site_manage.integration.get_total_providers_for_super_admin`.

    Returns:
        The 5 keys that `/users/super-admin/stats/` publishes. T-11 did not
        change the API contract.
    """
    today = timezone.now().date()

    total_companies = Company.objects.count()

    active_subscriptions = Subscription.objects.filter(
        is_active=True, end_date__gte=today
    ).count()
    mrr = Subscription.objects.filter(is_active=True, end_date__gte=today).aggregate(
        total=Sum("price")
    )["total"] or Decimal("0.00")
    pending_approvals = Company.objects.filter(is_active=False).count()

    return {
        "total_companies": total_companies,
        "total_providers": total_providers,
        "active_subscriptions": active_subscriptions,
        "mrr": mrr,
        "pending_approvals": pending_approvals,
    }
