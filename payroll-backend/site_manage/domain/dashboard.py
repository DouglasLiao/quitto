"""
Dashboard figures - pure arithmetic over rows the selector already fetched.

The selector `dashboard_overview_for_company` used to aggregate and compute the
trends itself. Now it only queries; the shape of the monthly aggregation and
the growth percentages are worked out here, with no database.

The output shape (floats, lower-case status keys, percentages in 0-100) is the
dashboard's API contract and is kept as it was.
"""

from decimal import Decimal
from typing import Iterable

STATUS_KEYS = ("draft", "closed", "paid")


def _empty_month() -> dict:
    return {
        **{key: {"count": 0, "value": 0} for key in STATUS_KEYS},
        "total_count": 0,
        "total_value": 0,
        "avg_value": 0,
    }


def monthly_aggregation(rows: Iterable[dict]) -> dict:
    """
    Group `{reference_month, status, count, total_value}` rows by month.

    Returns:
        `{"MM/YYYY": {draft|closed|paid: {count, value}, total_count,
        total_value, avg_value}}`.
    """
    months: dict = {}
    for row in rows:
        month = months.setdefault(row["reference_month"], _empty_month())
        value = float(row["total_value"] or Decimal("0"))
        month[row["status"].lower()] = {"count": row["count"], "value": value}
        month["total_count"] += row["count"]
        month["total_value"] += value

    for month in months.values():
        if month["total_count"] > 0:
            month["avg_value"] = month["total_value"] / month["total_count"]
    return months


def _chronological(reference_month: str) -> tuple[str, str]:
    month, year = reference_month.split("/")
    return year, month


def _percent_change(current: float, previous: float) -> float:
    return ((current - previous) / previous) * 100


def trends(monthly: dict) -> dict:
    """
    Compare the last month of the aggregation with the one before it.

    Both changes stay 0 when there are fewer than two months, or when the
    previous month is 0 (no division by zero).
    """
    result = {
        "monthly_growth_percentage": 0,
        "period_vs_previous": {"payrolls_change": 0, "value_change": 0},
    }
    ordered = sorted(monthly, key=_chronological)
    if len(ordered) < 2:
        return result

    last, previous = monthly[ordered[-1]], monthly[ordered[-2]]
    last_total = sum(last[key]["value"] for key in STATUS_KEYS)
    previous_total = sum(previous[key]["value"] for key in STATUS_KEYS)
    if previous_total > 0:
        change = _percent_change(last_total, previous_total)
        result["monthly_growth_percentage"] = change
        result["period_vs_previous"]["value_change"] = change
    if previous["total_count"] > 0:
        result["period_vs_previous"]["payrolls_change"] = _percent_change(
            last["total_count"], previous["total_count"]
        )
    return result
