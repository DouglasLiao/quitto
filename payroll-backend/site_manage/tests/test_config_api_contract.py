"""
CONTRACT tests for the payroll configuration endpoints (task T-10).

These tests were written **before** the views moved from `users/api/` to
`site_manage/api/`, and they passed against the old code. After the move they
run again unchanged: that is the proof that nothing observable changed.

What counts as the contract here, and therefore cannot change:

* the URLs stay under `/users/` — `math-templates/` and `payroll-configs/`;
* the route *names* stay the same (the frontend and reverse() depend on them);
* identical status codes, payload shape, pagination and permissions.

The only thing that changes is where the code lives: `PayrollMathTemplate` and
`PayrollConfiguration` are `site_manage` models, so the views and the service
that handle them move to the app that owns the domain.
"""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from site_manage.infrastructure.models import (
    PayrollConfiguration,
    PayrollMathTemplate,
)
from testing.factories import CompanyFactory, UserFactory
from users.models import UserRole

pytestmark = pytest.mark.django_db


@pytest.fixture
def super_admin():
    return UserFactory(role=UserRole.SUPER_ADMIN, company=None, is_staff=True)


@pytest.fixture
def api(super_admin):
    client = APIClient()
    client.force_authenticate(user=super_admin)
    return client


@pytest.fixture
def company():
    return CompanyFactory()


@pytest.fixture
def config(company):
    return PayrollConfiguration.objects.create(company=company)


@pytest.fixture
def template():
    return PayrollMathTemplate.objects.create(
        name="High Performance",
        description="Test template",
        overtime_percentage=Decimal("200.00"),
        night_shift_percentage=Decimal("30.00"),
        holiday_percentage=Decimal("150.00"),
        advance_percentage=Decimal("45.00"),
    )


def _results(response):
    """Unwrap the paginated response."""
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


# ==============================================================================
# The URLs and the route names cannot change
# ==============================================================================


@pytest.mark.parametrize(
    ("name", "args", "path"),
    [
        ("math-template-list-create", (), "/users/math-templates/"),
        ("math-template-detail", (7,), "/users/math-templates/7/"),
        ("payroll-config-list-create", (), "/users/payroll-configs/"),
        (
            "payroll-config-apply-template",
            (),
            "/users/payroll-configs/apply-template/",
        ),
        ("payroll-config-detail", (7,), "/users/payroll-configs/7/"),
    ],
)
def test_routes_resolve_to_the_same_paths(name, args, path):
    assert reverse(name, args=args) == path


# ==============================================================================
# Math templates — listing and creation
# ==============================================================================


def test_listing_templates_returns_200_paginated(api, template):
    response = api.get(reverse("math-template-list-create"))

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}
    names = [t["name"] for t in _results(response)]
    assert "High Performance" in names
    assert "Default" in names  # guaranteed by migration 0006 (T-07)


def test_listing_templates_is_ordered_by_name(api, template):
    response = api.get(reverse("math-template-list-create"))
    names = [t["name"] for t in _results(response)]
    assert names == sorted(names)


def test_serialized_template_shape(api, template):
    response = api.get(reverse("math-template-detail", args=[template.id]))

    assert response.status_code == 200
    expected = {
        "id",
        "name",
        "description",
        "is_default",
        "overtime_percentage",
        "night_shift_percentage",
        "holiday_percentage",
        "advance_percentage",
        "transport_voucher_type",
        "business_days_rule",
        # Derived fields (`get_*_display`) that the serializer exposes.
        "transport_voucher_type_display",
        "business_days_rule_display",
        "created_at",
        "updated_at",
    }
    assert set(response.data) == expected
    assert response.data["overtime_percentage"] == "200.00"


def test_creating_a_template_returns_201(api):
    payload = {
        "name": "New Template",
        "description": "created in the test",
        "overtime_percentage": "60.00",
        "night_shift_percentage": "25.00",
        "holiday_percentage": "110.00",
        "advance_percentage": "35.00",
    }

    response = api.post(reverse("math-template-list-create"), payload, format="json")

    assert response.status_code == 201
    assert response.data["name"] == "New Template"
    assert PayrollMathTemplate.objects.filter(name="New Template").exists()


def test_creating_a_template_with_a_duplicate_name_returns_400(api, template):
    response = api.post(
        reverse("math-template-list-create"),
        {"name": template.name},
        format="json",
    )
    assert response.status_code == 400


def test_creating_a_template_without_a_name_returns_400(api):
    response = api.post(
        reverse("math-template-list-create"), {"description": "no name"}, format="json"
    )
    assert response.status_code == 400


# ==============================================================================
# Math templates — detail, update, deletion
# ==============================================================================


def test_updating_a_template_with_put(api, template):
    response = api.put(
        reverse("math-template-detail", args=[template.id]),
        {"name": "Renamed", "overtime_percentage": "75.00"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["name"] == "Renamed"
    template.refresh_from_db()
    assert template.overtime_percentage == Decimal("75.00")


def test_updating_a_template_with_patch(api, template):
    response = api.patch(
        reverse("math-template-detail", args=[template.id]),
        {"overtime_percentage": "80.00"},
        format="json",
    )

    assert response.status_code == 200
    template.refresh_from_db()
    assert template.overtime_percentage == Decimal("80.00")
    assert template.name == "High Performance"  # unchanged


def test_deleting_a_template_returns_204(api, template):
    response = api.delete(reverse("math-template-detail", args=[template.id]))

    assert response.status_code == 204
    assert not PayrollMathTemplate.objects.filter(pk=template.id).exists()


def test_a_missing_template_returns_404(api):
    assert api.get(reverse("math-template-detail", args=[999999])).status_code == 404


def test_the_default_template_cannot_be_changed_with_put(api):
    default = PayrollMathTemplate.objects.get(is_default=True)

    response = api.put(
        reverse("math-template-detail", args=[default.id]),
        {"name": "Hacked"},
        format="json",
    )

    assert response.status_code == 403
    assert response.data["error"]["message"] == "error.template_default_immutable"


def test_the_default_template_cannot_be_changed_with_patch(api):
    default = PayrollMathTemplate.objects.get(is_default=True)

    response = api.patch(
        reverse("math-template-detail", args=[default.id]),
        {"overtime_percentage": "999.00"},
        format="json",
    )

    assert response.status_code == 403
    default.refresh_from_db()
    assert default.overtime_percentage == Decimal("50.00")


def test_the_default_template_cannot_be_deleted(api):
    default = PayrollMathTemplate.objects.get(is_default=True)

    response = api.delete(reverse("math-template-detail", args=[default.id]))

    assert response.status_code == 403
    assert response.data["error"]["message"] == "error.template_default_undeletable"
    assert PayrollMathTemplate.objects.filter(pk=default.id).exists()


# ==============================================================================
# Payroll configs
# ==============================================================================


def test_listing_configs_returns_200_paginated(api, config):
    response = api.get(reverse("payroll-config-list-create"))

    assert response.status_code == 200
    assert set(response.data) == {"count", "next", "previous", "results"}
    assert len(_results(response)) == 1


def test_listing_configs_filters_by_company_id(api, config):
    other = CompanyFactory()
    PayrollConfiguration.objects.create(company=other)

    response = api.get(
        reverse("payroll-config-list-create"), {"company_id": config.company_id}
    )

    results = _results(response)
    assert len(results) == 1
    assert results[0]["company"] == config.company_id


def test_serialized_config_shape(api, config):
    response = api.get(reverse("payroll-config-detail", args=[config.id]))

    assert response.status_code == 200
    expected = {
        "id",
        "company",
        "company_name",
        "overtime_percentage",
        "night_shift_percentage",
        "holiday_percentage",
        "advance_percentage",
        "transport_voucher_type",
        "business_days_rule",
        "transport_voucher_type_display",
        "business_days_rule_display",
        "created_at",
        "updated_at",
    }
    assert set(response.data) == expected
    assert response.data["overtime_percentage"] == "50.00"


def test_creating_a_config_with_post_is_broken_today(api):
    """
    BUG FOUND BY THIS TEST (reported, not fixed) — task T-10.

    `POST /users/payroll-configs/` is unreachable by construction:
    `PayrollConfigurationSerializer` lists `company` in `read_only_fields`, so
    the `company_id` the client sends is **dropped** and the INSERT reaches the
    database with `company_id = NULL`, violating NOT NULL. The result is a
    **500**, not a 201 and not a 400.

    In other words: there is no way to create a configuration through this
    endpoint. The only path that works is
    `POST /payroll-configs/apply-template/`, which uses `get_or_create` in the
    service.

    Fixing it is an API contract change (the endpoint would start accepting
    `company`) and belongs to T-12/T-13, with approval. T-10 promises **zero
    observable change**, so this only pins the current behaviour.
    """
    new_company = CompanyFactory()

    response = api.post(
        reverse("payroll-config-list-create"),
        {"company": new_company.id, "overtime_percentage": "70.00"},
        format="json",
    )

    assert response.status_code == 500
    # Nothing else is queried here on purpose: the IntegrityError leaves the
    # transaction unusable ("You can't execute queries until the end of the
    # 'atomic' block"), which is part of the defect being recorded.


def test_updating_a_config_with_patch(api, config):
    response = api.patch(
        reverse("payroll-config-detail", args=[config.id]),
        {"overtime_percentage": "100.00", "night_shift_percentage": "30.00"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["overtime_percentage"] == "100.00"
    config.refresh_from_db()
    assert config.overtime_percentage == Decimal("100.00")


def test_updating_a_config_with_put(api, config):
    response = api.put(
        reverse("payroll-config-detail", args=[config.id]),
        {"overtime_percentage": "90.00"},
        format="json",
    )

    assert response.status_code == 200
    config.refresh_from_db()
    assert config.overtime_percentage == Decimal("90.00")


def test_deleting_a_config_returns_204(api, config):
    response = api.delete(reverse("payroll-config-detail", args=[config.id]))

    assert response.status_code == 204
    assert not PayrollConfiguration.objects.filter(pk=config.id).exists()


def test_a_missing_config_returns_404(api):
    assert api.get(reverse("payroll-config-detail", args=[999999])).status_code == 404


# ==============================================================================
# apply-template
# ==============================================================================


def test_apply_template_creates_and_fills_the_config(api, company, template):
    assert not PayrollConfiguration.objects.filter(company=company).exists()

    response = api.post(
        reverse("payroll-config-apply-template"),
        {"company_id": company.id, "template_id": template.id},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["overtime_percentage"] == "200.00"

    config = PayrollConfiguration.objects.get(company=company)
    assert config.overtime_percentage == Decimal("200.00")
    assert config.night_shift_percentage == Decimal("30.00")
    assert config.holiday_percentage == Decimal("150.00")
    assert config.advance_percentage == Decimal("45.00")


def test_apply_template_updates_an_existing_config(api, config, template):
    response = api.post(
        reverse("payroll-config-apply-template"),
        {"company_id": config.company_id, "template_id": template.id},
        format="json",
    )

    assert response.status_code == 200
    config.refresh_from_db()
    assert config.overtime_percentage == Decimal("200.00")
    assert PayrollConfiguration.objects.filter(company=config.company).count() == 1


@pytest.mark.parametrize(
    "payload",
    [{}, {"company_id": 1}, {"template_id": 1}],
)
def test_apply_template_requires_both_ids(api, payload):
    response = api.post(
        reverse("payroll-config-apply-template"), payload, format="json"
    )

    assert response.status_code == 400
    assert response.data["error"]["message"] == "error.config_apply_template_params_required"


def test_apply_template_with_a_missing_company_returns_404(api, template):
    response = api.post(
        reverse("payroll-config-apply-template"),
        {"company_id": 999999, "template_id": template.id},
        format="json",
    )

    assert response.status_code == 404
    assert response.data["error"]["message"] == "error.company_not_found"


def test_apply_template_with_a_missing_template_returns_404(api, company):
    response = api.post(
        reverse("payroll-config-apply-template"),
        {"company_id": company.id, "template_id": 999999},
        format="json",
    )

    assert response.status_code == 404
    assert response.data["error"]["message"] == "error.template_not_found"


# ==============================================================================
# Permissions — SUPER_ADMIN only
# ==============================================================================


@pytest.fixture
def api_customer_admin():
    user = UserFactory(role=UserRole.CUSTOMER_ADMIN, company=CompanyFactory())
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("math-template-list-create", ()),
        ("payroll-config-list-create", ()),
    ],
)
def test_customer_admin_cannot_reach_the_listings(api_customer_admin, name, args):
    response = api_customer_admin.get(reverse(name, args=args))
    assert response.status_code == 403


def test_customer_admin_cannot_change_a_template(api_customer_admin, template):
    response = api_customer_admin.patch(
        reverse("math-template-detail", args=[template.id]),
        {"overtime_percentage": "1.00"},
        format="json",
    )
    assert response.status_code == 403


def test_customer_admin_cannot_apply_a_template(api_customer_admin, company, template):
    response = api_customer_admin.post(
        reverse("payroll-config-apply-template"),
        {"company_id": company.id, "template_id": template.id},
        format="json",
    )
    assert response.status_code == 403


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("math-template-list-create", ()),
        ("math-template-detail", (1,)),
        ("payroll-config-list-create", ()),
        ("payroll-config-detail", (1,)),
        ("payroll-config-apply-template", ()),
    ],
)
def test_an_anonymous_user_cannot_reach_any_config_endpoint(name, args):
    response = APIClient().get(reverse(name, args=args))
    assert response.status_code in (401, 403)
