"""
E2 (subscription renewal input), S2 (refresh token from the cookie, rotation,
revocation on logout) and S3 (no personal data in logs).

Written before the fix: against the old code the renewal answered 500 for a
bad date, the refresh endpoint ignored the cookie, logout did not revoke the
refresh token, and the reset request logged the e-mail address.
"""

import logging
from datetime import date
from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages
from testing.factories import CompanyFactory, SubscriptionFactory, UserFactory
from users.models import UserRole

pytestmark = pytest.mark.django_db

PASSWORD = "Str0ng-Passw0rd!"


@pytest.fixture(autouse=True)
def _clear_throttle_history():
    cache.clear()
    yield
    cache.clear()


def _error(res):
    return res.json()["error"]


# ── E2: POST /users/subscriptions/<pk>/renew/ ───────────────────────────────


@pytest.fixture
def super_client():
    client = APIClient()
    client.force_authenticate(UserFactory(company=None, role=UserRole.SUPER_ADMIN))
    return client


def test_renew_with_a_malformed_date_is_400_not_500(super_client):
    sub = SubscriptionFactory()

    res = super_client.post(
        reverse("subscription-renew", args=[sub.id]), {"end_date": "amanha"}, format="json"
    )

    assert res.status_code == 400
    assert _error(res)["field_errors"] == {"end_date": [ErrorMessages.INVALID_DATE_FORMAT]}


def test_renew_with_an_unknown_plan_keeps_its_error(super_client):
    sub = SubscriptionFactory()

    res = super_client.post(
        reverse("subscription-renew", args=[sub.id]), {"plan_type": "XX"}, format="json"
    )

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.SUBSCRIPTION_ERROR


def test_renew_success(super_client):
    sub = SubscriptionFactory(is_active=False)

    res = super_client.post(
        reverse("subscription-renew", args=[sub.id]),
        {"end_date": "2027-03-31"},
        format="json",
    )

    assert res.status_code == 200, res.json()
    sub.refresh_from_db()
    assert sub.end_date == date(2027, 3, 31)
    assert sub.is_active


# ── S2: refresh token ───────────────────────────────────────────────────────


@pytest.fixture
def user():
    user = UserFactory(company=CompanyFactory(), role=UserRole.CUSTOMER_ADMIN)
    user.set_password(PASSWORD)
    user.save()
    return user


def _login(client, user):
    res = client.post(
        reverse("users_token_obtain_pair"),
        {"username": user.username, "password": PASSWORD},
        format="json",
    )
    assert res.status_code == 200
    return res


def test_refresh_reads_the_cookie_and_rotates_both_cookies(user):
    client = APIClient()
    login = _login(client, user)
    old_access = login.cookies["access_token"].value
    old_refresh = login.cookies["refresh_token"].value

    res = client.post(reverse("users_token_refresh"))

    assert res.status_code == 200
    assert res.cookies["access_token"].value not in ("", old_access)
    assert res.cookies["refresh_token"].value not in ("", old_refresh)
    assert res.cookies["access_token"]["httponly"]
    # Same rule as login: tokens never travel in the body.
    assert "access" not in res.json() and "refresh" not in res.json()


def test_a_rotated_refresh_token_cannot_be_reused(user):
    client = APIClient()
    old_refresh = _login(client, user).cookies["refresh_token"].value
    assert client.post(reverse("users_token_refresh")).status_code == 200

    replay = APIClient()
    replay.cookies["refresh_token"] = old_refresh

    assert replay.post(reverse("users_token_refresh")).status_code == 401


def test_logout_revokes_the_refresh_token(user):
    client = APIClient()
    refresh = _login(client, user).cookies["refresh_token"].value

    assert client.post(reverse("users_logout")).status_code == 200

    replay = APIClient()
    replay.cookies["refresh_token"] = refresh
    assert replay.post(reverse("users_token_refresh")).status_code == 401


def test_refresh_without_any_token_is_401():
    assert APIClient().post(reverse("users_token_refresh")).status_code == 401


def test_logout_still_works_without_a_session():
    assert APIClient().post(reverse("users_logout")).status_code == 200


# ── S3: no personal data in logs ────────────────────────────────────────────


@mock.patch("utils.redis_publisher.event_publisher.publish_password_reset_requested")
def test_reset_request_does_not_log_the_email(_publish, caplog):
    caplog.set_level(logging.DEBUG)

    APIClient().post(
        reverse("users_password_reset_request"), {"email": "ghost@example.com"}
    )

    assert "ghost@example.com" not in caplog.text


@mock.patch("users.application.commands.company_manager.CompanyManager.notify_registration")
def test_registration_does_not_log_identifiers(_notify, caplog):
    caplog.set_level(logging.DEBUG)
    body = {
        "email": "owner@example.com",
        "username": "owner-login",
        "password": PASSWORD,
        "password_confirm": PASSWORD,
        "company_name": "Acme",
        "company_cnpj": "12.345.678/0001-90",
    }

    assert APIClient().post(reverse("users_register"), body, format="json").status_code == 201

    for secret in ("owner@example.com", "owner-login", "12.345.678/0001-90"):
        assert secret not in caplog.text
