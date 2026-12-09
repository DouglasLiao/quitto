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

from django.db.models import Count, Q, QuerySet, Sum

from site_manage.infrastructure.models import (
    Payment,
    Payroll,
    PayrollConfiguration,
    PayrollMathTemplate,
    PayrollStatus,
    Provider,
)
from users.models import User, UserRole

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
    # A user without a role (AnonymousUser, e.g. during OpenAPI generation)
    # sees nothing - this keeps views free of model access (ADR 0015).
    role = getattr(user, "role", None)

    if role == UserRole.SUPER_ADMIN:
        return base_qs.all()

    if role == UserRole.CUSTOMER_ADMIN:
        return base_qs.filter(provider__company=user.company)

    if role == UserRole.PROVIDER:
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


def payroll_list_filtered(
    *,
    user: User,
    status: Optional[str] = None,
    reference_month: Optional[str] = None,
    provider_id=None,
) -> QuerySet:
    """
    The `GET /payrolls/` listing: the user's scope plus the optional filters.

    T-06: ordered by the derived `reference_date`, newest first. Ordering by
    `reference_month` (text "MM/YYYY") sorted 02/2026 before 12/2025.
    """
    qs = payroll_list_for_user(user=user).order_by("-reference_date", "provider__name")
    if status:
        qs = qs.filter(status=status)
    if reference_month:
        qs = qs.filter(reference_month=reference_month)
    if provider_id:
        qs = qs.filter(provider_id=provider_id)
    return qs


def payroll_stats_for_user(*, user: User) -> dict:
    """
    Compute payroll status counts for the user's scope in a single query.
    """
    agg = payroll_list_for_user(user=user).aggregate(
        total=Count("id"),
        draft=Count("id", filter=Q(status=PayrollStatus.DRAFT)),
        paid=Count("id", filter=Q(status=PayrollStatus.PAID)),
    )
    return {
        "total": agg["total"] or 0,
        "draft": agg["draft"] or 0,
        "paid": agg["paid"] or 0,
    }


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
    total_providers = Provider.objects.filter(company_id=company_id).count()
    agg = Payroll.objects.filter(provider__company_id=company_id).aggregate(
        total_payrolls=Count("id"),
        draft_payrolls=Count("id", filter=Q(status=PayrollStatus.DRAFT)),
        closed_payrolls=Count("id", filter=Q(status=PayrollStatus.CLOSED)),
        paid_payrolls=Count("id", filter=Q(status=PayrollStatus.PAID)),
        total_value=Sum("net_value"),
        paid_value=Sum("net_value", filter=Q(status=PayrollStatus.PAID)),
        pending_value=Sum(
            "net_value",
            filter=Q(status__in=[PayrollStatus.DRAFT, PayrollStatus.CLOSED]),
        ),
    )

    total_payrolls = agg["total_payrolls"] or 0
    draft_payrolls = agg["draft_payrolls"] or 0
    closed_payrolls = agg["closed_payrolls"] or 0
    paid_payrolls = agg["paid_payrolls"] or 0

    total_value = agg["total_value"] or Decimal("0")
    paid_value = agg["paid_value"] or Decimal("0")
    pending_value = agg["pending_value"] or Decimal("0")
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


def dashboard_overview_for_company(
    *, company_id: int, months_in_range: Optional[list[str]] = None
) -> dict:
    """
    Compute full dashboard overview (stats, monthly aggregation, trends, and
    recent payrolls) for a company.
    """
    stats = dashboard_stats_for_company(company_id=company_id)

    company_payrolls = Payroll.objects.filter(provider__company_id=company_id)
    if months_in_range:
        company_payrolls = company_payrolls.filter(
            reference_month__in=months_in_range
        )

    monthly_aggregated = (
        company_payrolls.values("reference_month", "status")
        .annotate(count=Count("id"), total_value=Sum("net_value"))
        .order_by("reference_month", "status")
    )

    monthly_data: dict = {}
    for item in monthly_aggregated:
        month = item["reference_month"]
        item_status = item["status"].lower()

        if month not in monthly_data:
            monthly_data[month] = {
                "draft": {"count": 0, "value": 0},
                "closed": {"count": 0, "value": 0},
                "paid": {"count": 0, "value": 0},
                "total_count": 0,
                "total_value": 0,
                "avg_value": 0,
            }

        monthly_data[month][item_status] = {
            "count": item["count"],
            "value": float(item["total_value"] or Decimal("0")),
        }
        monthly_data[month]["total_count"] += item["count"]
        monthly_data[month]["total_value"] += float(
            item["total_value"] or Decimal("0")
        )

    for month in monthly_data:
        count = monthly_data[month]["total_count"]
        if count > 0:
            monthly_data[month]["avg_value"] = (
                monthly_data[month]["total_value"] / count
            )

    trends: dict = {
        "monthly_growth_percentage": 0,
        "period_vs_previous": {
            "payrolls_change": 0,
            "value_change": 0,
        },
    }
    sorted_months = sorted(
        monthly_data.keys(), key=lambda x: (x.split("/")[1], x.split("/")[0])
    )
    if len(sorted_months) >= 2:
        last_month = sorted_months[-1]
        prev_month = sorted_months[-2]
        last_total = sum(
            monthly_data[last_month][s]["value"] for s in ["draft", "closed", "paid"]
        )
        prev_total = sum(
            monthly_data[prev_month][s]["value"] for s in ["draft", "closed", "paid"]
        )
        last_count = monthly_data[last_month]["total_count"]
        prev_count = monthly_data[prev_month]["total_count"]
        if prev_total > 0:
            trends["monthly_growth_percentage"] = (
                (last_total - prev_total) / prev_total
            ) * 100
            trends["period_vs_previous"]["value_change"] = (
                (last_total - prev_total) / prev_total
            ) * 100
        if prev_count > 0:
            trends["period_vs_previous"]["payrolls_change"] = (
                (last_count - prev_count) / prev_count
            ) * 100

    recent_payrolls = company_payrolls.select_related("provider").order_by(
        "-created_at"
    )[:10]

    return {
        "stats": stats,
        "monthly_aggregation": monthly_data,
        "trends": trends,
        "recent_payrolls": recent_payrolls,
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
    # A user without a role (AnonymousUser) sees nothing; see above.
    role = getattr(user, "role", None)

    if role == UserRole.SUPER_ADMIN:
        return Provider.objects.select_related("company").all()

    if role == UserRole.CUSTOMER_ADMIN:
        return Provider.objects.filter(company=user.company).select_related("company")

    if role == UserRole.PROVIDER:
        return Provider.objects.filter(user=user).select_related("company")

    return Provider.objects.none()


def provider_list_filtered(
    *,
    user: User,
    role: Optional[str] = None,
    payment_method: Optional[str] = None,
    search: Optional[str] = None,
) -> QuerySet:
    """
    The `GET /providers/` listing: the user's scope, ordered by name.

    `role` and `payment_method` match exactly; `search` matches name or role,
    case-insensitively.
    """
    qs = provider_list_for_user(user=user).order_by("name")
    if role:
        qs = qs.filter(role=role)
    if payment_method:
        qs = qs.filter(payment_method=payment_method)
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(role__icontains=search))
    return qs


def provider_list_for_company(*, company_id: int) -> QuerySet:
    """Every provider of one company (Super Admin's company drill-down)."""
    return Provider.objects.select_related("company").filter(company_id=company_id)


def provider_count_total() -> int:
    """How many providers the whole platform has (Super Admin stats)."""
    return Provider.objects.count()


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


def provider_exists(*, provider_id: int) -> bool:
    """
    Whether a provider with this ID exists at all, regardless of tenant.

    Only for telling "not yours" (403) apart from "does not exist" (404) where
    the API contract makes that distinction (`POST /payrolls/calculate/`).
    """
    return Provider.objects.filter(pk=provider_id).exists()


def payment_get_for_company(*, payment_id: int, company) -> Optional[Payment]:
    """
    Return a payment scoped to the caller's company, or None.

    Tenant scoping goes through provider -> company, so another tenant's
    payment is indistinguishable from a missing one (the receipt answers 404).
    """
    return (
        Payment.objects.select_related("provider")
        .filter(pk=payment_id, provider__company=company)
        .first()
    )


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
