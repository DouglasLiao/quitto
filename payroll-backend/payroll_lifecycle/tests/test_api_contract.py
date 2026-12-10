"""
With the flag on, the transition routes keep their contract (URLs, bodies,
statuses, error keys) and are served by the event-sourced lifecycle.
With the flag off, nothing changes.
"""

import pytest
from django.urls import reverse

from core.messages import ErrorMessages
from payroll_lifecycle.application.commands import handlers
from payroll_lifecycle.application.projections.async_projector import drain
from payroll_lifecycle.infrastructure.models import EventRecord
from site_manage.api.serializers import PayrollDetailSerializer
from site_manage.infrastructure.models import Payroll

pytestmark = pytest.mark.django_db

EVENT_SOURCED = pytest.mark.urls("payroll_lifecycle.tests.urls_event_sourced")


def _error(res):
    return res.json()["error"]


def _transition(client, payroll, action):
    return client.post(
        f"/payrolls/{payroll.id}/transition/", {"action": action}, format="json"
    )


@EVENT_SOURCED
def test_transition_answers_with_the_payroll_detail_and_records_events(admin_client, draft):
    res = _transition(admin_client, draft, "close")

    assert res.status_code == 200, res.json()
    draft.refresh_from_db()
    assert res.json() == PayrollDetailSerializer(draft).data
    assert res.json()["status"] == "CLOSED"
    assert EventRecord.objects.filter(stream_id=f"payroll-{draft.id}").count() == 2


@EVENT_SOURCED
@pytest.mark.parametrize(
    "path, status_after",
    [("close", "CLOSED"), ("mark-as-paid", "PAID"), ("reopen", "DRAFT")],
)
def test_the_legacy_routes_are_served_by_the_lifecycle_too(
    admin_client, draft, path, status_after
):
    if path != "close":
        assert admin_client.post(f"/payrolls/{draft.id}/close/").status_code == 200

    res = admin_client.post(f"/payrolls/{draft.id}/{path}/")

    assert res.status_code == 200, res.json()
    assert res.json()["status"] == status_after
    assert EventRecord.objects.exists()


@EVENT_SOURCED
def test_the_route_names_resolve_to_the_lifecycle_views(draft):
    assert reverse("payroll-transition", args=[draft.id]) == f"/payrolls/{draft.id}/transition/"


@EVENT_SOURCED
@pytest.mark.parametrize("body", [{"action": "approve"}, {}])
def test_an_unknown_action_is_400(admin_client, draft, body):
    res = admin_client.post(f"/payrolls/{draft.id}/transition/", body, format="json")
    assert res.status_code == 400
    assert _error(res)["message"] == ErrorMessages.PAYROLL_INVALID_ACTION


@EVENT_SOURCED
def test_an_illegal_transition_is_409_with_the_same_key(admin_client, draft):
    res = _transition(admin_client, draft, "mark-paid")
    assert res.status_code == 409
    assert _error(res)["message"] == ErrorMessages.PAYROLL_INVALID_TRANSITION
    assert not EventRecord.objects.exists()


@EVENT_SOURCED
def test_another_companys_payroll_is_404(admin_client, other_company, make_draft):
    foreign = make_draft(other_company)
    res = _transition(admin_client, foreign, "close")
    assert res.status_code == 404
    assert _error(res)["message"] == ErrorMessages.PAYROLL_NOT_FOUND


@EVENT_SOURCED
def test_losing_a_race_is_409_payroll_concurrent_update(admin_client, draft, monkeypatch):
    assert _transition(admin_client, draft, "close").status_code == 200
    monkeypatch.setattr(handlers.event_store, "load_stream", lambda stream_id: [])

    res = _transition(admin_client, draft, "reopen")

    assert res.status_code == 409
    assert _error(res)["message"] == ErrorMessages.PAYROLL_CONCURRENT_UPDATE


@EVENT_SOURCED
def test_the_timeline_is_eventually_consistent_and_says_so(admin_client, draft):
    for action in ("close", "reopen"):
        assert _transition(admin_client, draft, action).status_code == 200

    # Right after the commands: the status is already final (synchronous),
    # the timeline is not (asynchronous), and the header admits it.
    before = admin_client.get(f"/payrolls/{draft.id}/timeline/")
    assert before.json() == []
    assert before["X-Timeline-Pending"] == "3"
    draft.refresh_from_db()
    assert draft.status == "DRAFT"

    drain()
    res = admin_client.get(f"/payrolls/{draft.id}/timeline/")

    assert res.status_code == 200
    assert res["X-Timeline-Pending"] == "0"
    assert [(e["version"], e["event_type"], e["status_after"]) for e in res.json()] == [
        (1, "LifecycleImported", "DRAFT"),
        (2, "PayrollClosed", "CLOSED"),
        (3, "PayrollReopened", "DRAFT"),
    ]


@pytest.mark.parametrize("foreign", [True, False])
def test_the_timeline_of_an_invisible_payroll_is_404(
    admin_client, other_company, make_draft, foreign
):
    payroll_id = make_draft(other_company).id if foreign else 999_999
    res = admin_client.get(f"/payrolls/{payroll_id}/timeline/")
    assert res.status_code == 404


def test_flag_off_transitions_stay_in_site_manage(admin_client, draft):
    res = _transition(admin_client, draft, "close")

    assert res.status_code == 200
    assert Payroll.objects.get(pk=draft.pk).status == "CLOSED"
    assert not EventRecord.objects.exists()
    assert admin_client.get(f"/payrolls/{draft.id}/timeline/").json() == []


def test_both_paths_answer_with_the_same_shape(
    admin_client, company, make_draft, settings
):
    legacy = _transition(admin_client, make_draft(company, "01/2026"), "close").json()
    settings.ROOT_URLCONF = "payroll_lifecycle.tests.urls_event_sourced"
    sourced = _transition(admin_client, make_draft(company, "02/2026"), "close").json()

    assert set(sourced) == set(legacy)
    assert sourced["status"] == legacy["status"] == "CLOSED"
