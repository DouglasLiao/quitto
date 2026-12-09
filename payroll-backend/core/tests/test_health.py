"""INFRA-6: the container healthcheck endpoint."""

from unittest import mock

import pytest
from django.db.utils import OperationalError
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_health_is_ok_when_the_database_answers():
    res = Client().get(reverse("health"))

    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert "no-cache" in res["Cache-Control"]


def test_health_needs_no_authentication():
    # Same request as above, explicitly with no credentials or cookies at all.
    res = Client(enforce_csrf_checks=True).get("/health/")

    assert res.status_code == 200


def test_health_reports_503_when_the_database_is_down():
    with mock.patch(
        "core.health.connection.cursor", side_effect=OperationalError("db down")
    ):
        res = Client().get(reverse("health"))

    assert res.status_code == 503
    assert res.json() == {"status": "unavailable"}
    # Nothing about the failure leaks to the caller.
    assert b"db down" not in res.content


def test_health_only_accepts_get():
    assert Client().post(reverse("health")).status_code == 405
