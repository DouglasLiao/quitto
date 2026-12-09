"""
Pure domain rules (ADR 0017): the payroll state machine, the dashboard
arithmetic and the mapping of domain errors to HTTP. No database.
"""

import pytest

from core.errors import DomainError, ErrorKind
from core.exceptions import custom_exception_handler
from core.messages import ErrorMessages
from site_manage.domain import dashboard, payroll_status
from site_manage.domain.exceptions import (
    InvalidPayrollInputError,
    PayrollNotDeletableError,
    PayrollNotEditableError,
    PayrollTransitionError,
)
from site_manage.infrastructure.models import PayrollStatus

# ── State machine ───────────────────────────────────────────────────────────


def test_domain_status_values_match_the_model_choices():
    assert {payroll_status.DRAFT, payroll_status.CLOSED, payroll_status.PAID} == set(
        PayrollStatus.values
    )


@pytest.mark.parametrize(
    "current, action, expected",
    [
        ("DRAFT", "close", "CLOSED"),
        ("CLOSED", "mark_paid", "PAID"),
        ("CLOSED", "reopen", "DRAFT"),
    ],
)
def test_allowed_transitions(current, action, expected):
    assert payroll_status.next_status(current, action) == expected


@pytest.mark.parametrize(
    "current, action",
    [
        ("DRAFT", "mark_paid"),
        ("DRAFT", "reopen"),
        ("CLOSED", "close"),
        ("PAID", "close"),
        ("PAID", "reopen"),
        ("PAID", "mark_paid"),
    ],
)
def test_refused_transitions(current, action):
    with pytest.raises(PayrollTransitionError):
        payroll_status.next_status(current, action)


@pytest.mark.parametrize("current", ["CLOSED", "PAID"])
def test_only_drafts_are_editable_and_deletable(current):
    payroll_status.ensure_editable("DRAFT")
    payroll_status.ensure_deletable("DRAFT")
    with pytest.raises(PayrollNotEditableError):
        payroll_status.ensure_editable(current)
    with pytest.raises(PayrollNotDeletableError):
        payroll_status.ensure_deletable(current)


# ── Dashboard arithmetic ────────────────────────────────────────────────────


def test_monthly_aggregation_and_trends():
    rows = [
        {"reference_month": "12/2025", "status": "PAID", "count": 2, "total_value": 200},
        {"reference_month": "01/2026", "status": "DRAFT", "count": 1, "total_value": 100},
        {"reference_month": "01/2026", "status": "CLOSED", "count": 2, "total_value": 200},
    ]

    monthly = dashboard.monthly_aggregation(rows)

    assert monthly["01/2026"]["total_count"] == 3
    assert monthly["01/2026"]["avg_value"] == 100
    assert monthly["12/2025"]["draft"] == {"count": 0, "value": 0}
    # 12/2025 sorts before 01/2026 chronologically, not lexicographically.
    trends = dashboard.trends(monthly)
    assert trends["monthly_growth_percentage"] == 50
    assert trends["period_vs_previous"] == {"payrolls_change": 50, "value_change": 50}


def test_trends_need_two_months_and_a_non_zero_baseline():
    single = dashboard.monthly_aggregation(
        [{"reference_month": "01/2026", "status": "PAID", "count": 1, "total_value": 10}]
    )
    zero_base = dashboard.monthly_aggregation(
        [
            {"reference_month": "12/2025", "status": "PAID", "count": 0, "total_value": 0},
            {"reference_month": "01/2026", "status": "PAID", "count": 1, "total_value": 10},
        ]
    )
    empty = {"monthly_growth_percentage": 0, "period_vs_previous": {"payrolls_change": 0, "value_change": 0}}
    assert dashboard.trends(single) == empty
    assert dashboard.trends(zero_base) == empty


# ── Central mapping of domain errors ────────────────────────────────────────


@pytest.mark.parametrize(
    "error, status, code",
    [
        (PayrollTransitionError(), 409, "conflict"),
        (InvalidPayrollInputError(), 400, "validation_error"),
        (type("Forbidden", (DomainError,), {"kind": ErrorKind.FORBIDDEN})(), 403, "permission_denied"),
        (type("Missing", (DomainError,), {"kind": ErrorKind.NOT_FOUND})(), 404, "not_found"),
    ],
)
def test_domain_errors_map_to_status_and_code(error, status, code):
    response = custom_exception_handler(error, {})

    assert response.status_code == status
    assert response.data["error"]["code"] == code


def test_the_free_text_never_reaches_the_client():
    response = custom_exception_handler(
        PayrollTransitionError("internal detail: payroll 42 of company 7"), {}
    )

    assert response.data["error"]["message"] == ErrorMessages.PAYROLL_INVALID_TRANSITION
    assert "internal detail" not in str(response.data)


def test_a_field_error_is_reported_on_its_field():
    field_error = type(
        "Taken", (DomainError,), {"field": "email", "message_key": "error.x"}
    )()

    response = custom_exception_handler(field_error, {})

    assert response.status_code == 400
    assert response.data["error"]["field_errors"] == {"email": ["error.x"]}
