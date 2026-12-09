"""
Selectors for the `users` app - read-side queries.

T-11: this module imports **nothing** from `site_manage`. The two functions
that needed payroll/provider data now receive it by injection, from their
callers. The dependency between the apps therefore runs in a single direction,
and there is no defensive late import left anywhere.
"""

from typing import Optional

from django.db.models import Count, Q, QuerySet

from users.integration import get_super_admin_stats_integration
from users.models import (
    Company,
    Subscription,
    User,
    UserRole,
)

# ==============================================================================
# SUBSCRIPTION SELECTORS
# ==============================================================================


def subscription_get_active_for_company(*, company: Company) -> Optional[Subscription]:
    return Subscription.objects.filter(company=company, is_active=True).first()


def subscription_can_add_provider(
    *, company: Company, current_provider_count: int
) -> bool:
    """
    Whether the company can still fit another provider under its current plan.

    Args:
        company: the company to check.
        current_provider_count: how many providers it already has. This is
            **injected** (T-11) because `Provider` is a `site_manage` model;
            this function used to call `site_manage.integration`, which
            inverted the dependency direction.

    Returns:
        False when there is no active subscription, or the plan limit was hit.
    """
    subscription = subscription_get_active_for_company(company=company)
    if not subscription:
        return False

    return current_provider_count < subscription.max_providers


def subscription_list(*, company_id=None) -> QuerySet:
    qs = Subscription.objects.all().order_by("-created_at")
    if company_id:
        qs = qs.filter(company_id=company_id)
    return qs


# ==============================================================================
# USER SELECTORS
# ==============================================================================


def user_list_for_company(*, company: Company, role: Optional[str] = None) -> QuerySet:
    qs = User.objects.filter(company=company).order_by("username")
    if role:
        qs = qs.filter(role=role)
    return qs


# ==============================================================================
# COMPANY SELECTORS
# ==============================================================================


def company_list_filtered(
    *,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
) -> QuerySet:
    qs = (
        Company.objects.select_related("subscription")
        .annotate(
            annotated_admin_count=Count(
                "users",
                filter=Q(users__role__in=[UserRole.CUSTOMER_ADMIN, UserRole.SUPER_ADMIN]),
                distinct=True,
            ),
            annotated_provider_count=Count("providers", distinct=True),
        )
        .order_by("name")
    )
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(cnpj__icontains=search))
    return qs


def company_get_by_id(*, company_id) -> Optional[Company]:
    return Company.objects.filter(pk=company_id).first()


# ==============================================================================
# SUPER ADMIN STATS
# ==============================================================================


def super_admin_stats(*, total_providers: int) -> dict:
    """
    Statistics for the Super Admin dashboard.

    `total_providers` is injected by the API layer (T-11) - see
    `users/api/views.py::SuperAdminStatsAPIView`.
    """
    return get_super_admin_stats_integration(total_providers=total_providers)
