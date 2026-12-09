"""
B2: characterization of the auth endpoints that used to be @api_view functions.

Written **before** converting them to class-based views and moving their
serializers/throttles out of `users/api/views.py`. Every test here ran green
against the function-based implementation and must stay green, unchanged,
afterwards: same URLs, methods, statuses, bodies, cookies and throttle limits.
"""

from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from core.messages import ErrorMessages, SuccessMessages
from testing.factories import CompanyFactory, UserFactory
from users.models import Company, User, UserRole

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_throttle_history():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user():
    user = UserFactory(
        company=CompanyFactory(), role=UserRole.CUSTOMER_ADMIN, username="alice"
    )
    user.set_password("old-password-123")
    user.save()
    return user


@pytest.fixture
def client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _error(res):
    return res.json()["error"]


# ── GET /users/auth/me/ ──────────────────────────────────────────────────────


def test_me_returns_the_profile_plus_the_inactivity_timeout(client, user):
    res = client.get(reverse("users_current_user"))

    assert res.status_code == 200
    body = res.json()
    assert body["id"] == user.id
    assert body["username"] == "alice"
    assert body["inactivity_timeout"] == user.inactivity_timeout


def test_me_requires_authentication():
    res = APIClient().get(reverse("users_current_user"))

    assert res.status_code == 401
    assert _error(res)["code"] == "not_authenticated"


def test_me_only_accepts_get(client):
    assert client.post(reverse("users_current_user")).status_code == 405


# ── POST /users/auth/logout/ ─────────────────────────────────────────────────


def test_logout_works_anonymously_and_expires_both_cookies():
    res = APIClient().post(reverse("users_logout"))

    assert res.status_code == 200
    assert res.json() == {"message": SuccessMessages.AUTH_LOGGED_OUT}
    for name in ("access_token", "refresh_token"):
        assert res.cookies[name].value == ""
        assert res.cookies[name]["max-age"] == 0


def test_logout_only_accepts_post():
    assert APIClient().get(reverse("users_logout")).status_code == 405


# ── POST /users/auth/change-password/ ────────────────────────────────────────


def test_change_password_requires_both_fields(client):
    res = client.post(reverse("users_change_password"), {"old_password": "x"})

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.AUTH_PASSWORDS_REQUIRED


def test_change_password_rejects_a_wrong_old_password(client):
    res = client.post(
        reverse("users_change_password"),
        {"old_password": "wrong", "new_password": "new-password-456"},
    )

    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.AUTH_INVALID_OLD_PASSWORD


def test_change_password_success(client, user):
    res = client.post(
        reverse("users_change_password"),
        {"old_password": "old-password-123", "new_password": "new-password-456"},
    )

    assert res.status_code == 200
    assert res.json() == {"message": SuccessMessages.AUTH_PASSWORD_CHANGED}
    user.refresh_from_db()
    assert user.check_password("new-password-456")


def test_change_password_requires_authentication():
    assert APIClient().post(reverse("users_change_password")).status_code == 401


def test_change_password_is_throttled_at_10_per_hour(client):
    url = reverse("users_change_password")
    statuses = [client.post(url, {}).status_code for _ in range(11)]

    assert statuses[:10] == [400] * 10
    assert statuses[10] == 429
    assert "Retry-After" in client.post(url, {})


# ── POST /users/auth/update-timeout/ ─────────────────────────────────────────


@pytest.mark.parametrize(
    "body, key",
    [
        ({}, ErrorMessages.USER_TIMEOUT_REQUIRED),
        ({"timeout": "abc"}, ErrorMessages.USER_TIMEOUT_INVALID),
        ({"timeout": 30}, ErrorMessages.USER_TIMEOUT_INVALID),  # below 60s
    ],
)
def test_update_timeout_validation(client, body, key):
    res = client.post(reverse("users_update_timeout"), body, format="json")

    assert res.status_code == 400
    assert _error(res)["field_errors"] == {"timeout": [key]}


def test_update_timeout_success(client, user):
    res = client.post(reverse("users_update_timeout"), {"timeout": 900}, format="json")

    assert res.status_code == 200
    assert res.json() == {
        "message": SuccessMessages.USER_TIMEOUT_UPDATED,
        "timeout": 900,
    }
    user.refresh_from_db()
    assert user.inactivity_timeout == 900


# ── POST /users/auth/register/ ───────────────────────────────────────────────


def _register_body(n=1):
    return {
        "email": f"owner{n}@example.com",
        "username": f"owner{n}",
        "password": "Str0ng-Passw0rd!",
        "password_confirm": "Str0ng-Passw0rd!",
        "first_name": "Owner",
        "last_name": "One",
        "company_name": f"Acme {n}",
        "company_cnpj": f"12.345.678/000{n}-90",
    }


@mock.patch(
    "users.application.commands.company_manager.CompanyManager.notify_registration"
)
def test_register_success_shape(_notify):
    res = APIClient().post(reverse("users_register"), _register_body(), format="json")

    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["message"] == SuccessMessages.AUTH_ACCOUNT_CREATED_PENDING
    assert set(body["user"]) == {
        "id",
        "username",
        "email",
        "first_name",
        "last_name",
        "company",
    }
    assert body["user"]["company"]["status"] == "PENDING_APPROVAL"
    assert User.objects.filter(email="owner1@example.com").exists()
    assert Company.objects.filter(name="Acme 1").exists()


def test_register_password_mismatch():
    body = _register_body() | {"password_confirm": "something-else"}

    res = APIClient().post(reverse("users_register"), body, format="json")

    assert res.status_code == 400
    assert _error(res)["field_errors"] == {
        "password_confirm": [ErrorMessages.AUTH_PASSWORDS_MISMATCH]
    }


@mock.patch(
    "users.application.commands.company_manager.CompanyManager.notify_registration"
)
def test_register_is_throttled_at_3_per_hour(_notify):
    client = APIClient()
    statuses = [
        client.post(
            reverse("users_register"), _register_body(n), format="json"
        ).status_code
        for n in range(1, 5)
    ]

    assert statuses == [201, 201, 201, 429]


# ── POST /users/auth/password-reset/{request,confirm}/ ───────────────────────


@mock.patch("utils.redis_publisher.event_publisher.publish_password_reset_requested")
def test_password_reset_shares_one_5_per_hour_bucket(_publish):
    client = APIClient()
    request_url = reverse("users_password_reset_request")
    confirm_url = reverse("users_password_reset_confirm")

    statuses = [
        client.post(request_url, {"email": "nobody@example.com"}).status_code
        for _ in range(3)
    ]
    statuses += [client.post(confirm_url, {"token": "x"}).status_code for _ in range(3)]

    # request and confirm share the `auth_password_reset` scope.
    assert statuses == [200, 200, 200, 400, 400, 429]


def test_password_reset_endpoints_only_accept_post():
    client = APIClient()
    assert client.get(reverse("users_password_reset_request")).status_code == 405
    assert client.get(reverse("users_password_reset_confirm")).status_code == 405
    assert client.get(reverse("users_register")).status_code == 405
