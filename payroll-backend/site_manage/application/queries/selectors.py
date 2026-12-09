"""
Selectors - the database query layer.

Following the Django-Styleguide, this module gathers every non-trivial database
query, keeping it out of the views and the services.

Rules:
- Selectors are functions that READ data (SELECT)
- Services are functions that WRITE data (INSERT/UPDATE/DELETE)
- Views only orchestrate: they call selectors/services and serialise responses
"""

from decimal import Decimal
from typing import Optional

from django.db.models import Q, QuerySet, Sum
from django.utils import timezone

from site_manage.infrastructure.models import (
    Payroll,
    PayrollConfiguration,
    PayrollMathTemplate,
    PayrollStatus,
    Provider,
)
from users.models import User

# ==============================================================================
# PAYROLL SELECTORS
# ==============================================================================


def payroll_list_for_user(*, user: User) -> QuerySet:
    """
    Return the payroll queryset scoped to the user's role.

    - SUPER_ADMIN: every payroll
    - CUSTOMER_ADMIN: the payrolls of the user's company
    - PROVIDER: only that provider's own payrolls

    Args:
        user: the authenticated user

    Returns:
        A Payroll QuerySet with select_related already applied
    """
    base_qs = Payroll.objects.select_related("provider__company").prefetch_related(
        "items"
    )

    if user.role == "SUPER_ADMIN":
        return base_qs.all()

    if user.role == "CUSTOMER_ADMIN":
        return base_qs.filter(provider__company=user.company)

    if user.role == "PROVIDER":
        return base_qs.filter(provider__user=user)

    return Payroll.objects.none()


def payroll_get_by_id(*, payroll_id: int, user: User) -> Optional[Payroll]:
    """
    Return a single payroll, honouring the user's scope.

    Args:
        payroll_id: payroll ID
        user: the authenticated user

    Returns:
        A Payroll instance, or None when not found or not permitted
    """
    qs = payroll_list_for_user(user=user)
    return (
        qs.filter(pk=payroll_id)
        .select_related("provider__company__payroll_config")
        .first()
    )


def payroll_filter(
    *,
    user: User,
    reference_month: Optional[str] = None,
    provider_id: Optional[int] = None,
    status: Optional[str] = None,
) -> QuerySet:
    """
    Filter payrolls with optional parameters.

    Args:
        user: the authenticated user (sets the base scope)
        reference_month: filter by month (MM/YYYY)
        provider_id: filter by provider
        status: filter by status (DRAFT, CLOSED, PAID)

    Returns:
        The filtered QuerySet
    """
    qs = payroll_list_for_user(user=user)

    if reference_month:
        qs = qs.filter(reference_month=reference_month)

    if provider_id:
        qs = qs.filter(provider_id=provider_id)

    if status:
        qs = qs.filter(status=status)

    return qs.order_by("-created_at")


# ==============================================================================
# DASHBOARD SELECTORS
# ==============================================================================


def dashboard_stats_for_company(*, company_id: int) -> dict:
    """
    Compute the dashboard statistics for a company.

    Returns the shape the frontend expects in EnhancedDashboardStats.stats:
    {
        total_providers: int,
        payrolls: { total, draft, closed, paid },
        financial: { total_value, pending_value, paid_value, average_payroll },
    }
    """
    providers_qs = Provider.objects.filter(company_id=company_id)
    payrolls_qs = Payroll.objects.filter(provider__company_id=company_id)

    total_providers = providers_qs.count()
    total_payrolls = payrolls_qs.count()
    draft_payrolls = payrolls_qs.filter(status=PayrollStatus.DRAFT).count()
    closed_payrolls = payrolls_qs.filter(status=PayrollStatus.CLOSED).count()
    paid_payrolls = payrolls_qs.filter(status=PayrollStatus.PAID).count()

    total_value = payrolls_qs.aggregate(total=Sum("net_value"))["total"] or Decimal("0")
    paid_value = payrolls_qs.filter(status=PayrollStatus.PAID).aggregate(
        total=Sum("net_value")
    )["total"] or Decimal("0")
    pending_value = payrolls_qs.filter(
        status__in=[PayrollStatus.DRAFT, PayrollStatus.CLOSED]
    ).aggregate(total=Sum("net_value"))["total"] or Decimal("0")
    average_payroll = (
        (total_value / total_payrolls) if total_payrolls > 0 else Decimal("0")
    )

    return {
        "total_providers": total_providers,
        "payrolls": {
            "total": total_payrolls,
            "draft": draft_payrolls,
            "closed": closed_payrolls,
            "paid": paid_payrolls,
        },
        "financial": {
            "total_value": float(total_value),
            "pending_value": float(pending_value),
            "paid_value": float(paid_value),
            "average_payroll": float(average_payroll),
        },
    }


# ==============================================================================
# PROVIDER SELECTORS
# ==============================================================================


def provider_list_for_user(*, user: User) -> QuerySet:
    """
    Return the provider queryset scoped to the user's role.

    Args:
        user: the authenticated user

    Returns:
        A Provider QuerySet
    """
    if user.role == "SUPER_ADMIN":
        return Provider.objects.select_related("company").all()

    if user.role == "CUSTOMER_ADMIN":
        return Provider.objects.filter(company=user.company).select_related("company")

    if user.role == "PROVIDER":
        return Provider.objects.filter(user=user).select_related("company")

    return Provider.objects.none()


def provider_count_for_company(*, company_id: int) -> int:
    """
    How many providers the company has.

    Used by the plan-limit check (T-11): the `site_manage` view counts here and
    injects the number into `subscription_can_add_provider`, instead of `users`
    querying `site_manage`.
    """
    return Provider.objects.filter(company_id=company_id).count()


def provider_get_by_id(*, provider_id: int, user: User) -> Optional[Provider]:
    """
    Return a single provider, honouring the user's scope.

    Args:
        provider_id: provider ID
        user: the authenticated user

    Returns:
        A Provider instance, or None
    """
    return provider_list_for_user(user=user).filter(pk=provider_id).first()


# ==============================================================================
# LOOKUP SELECTORS (get-by-id)
# ==============================================================================


def math_template_get_by_id(*, template_id) -> Optional[PayrollMathTemplate]:
    """
    Return a PayrollMathTemplate by ID, or None when not found.
    """
    return PayrollMathTemplate.objects.filter(pk=template_id).first()


def math_template_list() -> QuerySet:
    """
    Return every calculation template, ordered by name.

    A pure read (T-07). Until that task, this function created the default
    template whenever it was missing - meaning a `GET` wrote to the database
    (measured: 0 -> 1 row), and two concurrent requests against an empty
    database raced on the same unique `name`.

    The default template is now guaranteed to exist by the data migration
    `0006_default_payroll_math_template` and by the `populate_db` command.
    """
    return PayrollMathTemplate.objects.all().order_by("name")


def math_template_get_default() -> Optional[PayrollMathTemplate]:
    """
    Return the template flagged as the system default, or None.

    A pure read: callers that need a multiplier fallback when no template exists
    should use the domain constants (`DEFAULT_*_MULTIPLIER` in
    `site_manage.domain.payroll_calculator`).
    """
    return PayrollMathTemplate.objects.filter(is_default=True).first()


def payroll_config_list(*, company_id=None) -> QuerySet:
    """
    Return payroll configurations, optionally filtered by company.

    Args:
        company_id: company ID (optional)

    Returns:
        A PayrollConfiguration QuerySet
    """
    qs = PayrollConfiguration.objects.all()
    if company_id:
        qs = qs.filter(company_id=company_id)
    return qs
