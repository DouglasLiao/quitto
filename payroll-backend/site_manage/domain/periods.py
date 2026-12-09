"""
Reporting periods - pure date logic, no Django and no database.

The dashboard accepts either a named period (`7d`, `30d`, `90d`, `1y`, `all`)
or an explicit `start_date`/`end_date` pair. This module turns that input into
the list of `MM/YYYY` reference months the period covers. It used to live in
`DashboardView.get`.
"""

from datetime import date, datetime, timedelta
from typing import Optional

from dateutil.relativedelta import relativedelta

PERIOD_DAYS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
DEFAULT_PERIOD = "30d"


class InvalidPeriodDate(ValueError):
    """A `start_date`/`end_date` value is not in `YYYY-MM-DD` format."""


def resolve_period(
    *,
    today: date,
    period: Optional[str] = DEFAULT_PERIOD,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[Optional[date], date]:
    """
    Return `(start, end)` for the requested period.

    An explicit range wins when both ends are given. Otherwise the named period
    counts back from `today`; an unknown name (including `all`) means no lower
    bound, so `start` is None.

    Raises:
        InvalidPeriodDate: when an explicit date is malformed.
    """
    if start_date and end_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise InvalidPeriodDate(str(exc)) from exc
        return start, end

    days = PERIOD_DAYS.get(period)
    return (today - timedelta(days=days)) if days else None, today


def reference_months_between(start: Optional[date], end: date) -> Optional[list[str]]:
    """
    Every `MM/YYYY` month from `start` to `end`, both included.

    None when there is no lower bound: the caller then applies no month filter.
    """
    if start is None:
        return None
    months = []
    current = start.replace(day=1)
    last = end.replace(day=1)
    while current <= last:
        months.append(current.strftime("%m/%Y"))
        current += relativedelta(months=1)
    return months
