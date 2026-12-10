"""The event store: ordered streams, optimistic concurrency, append-only."""

from datetime import datetime, timezone

import pytest
from django.db import DatabaseError, connection, transaction
from django.db.models import ProtectedError

from payroll_lifecycle.domain.events import PayrollClosed, PayrollReopened
from payroll_lifecycle.domain.exceptions import ConcurrencyConflictError
from payroll_lifecycle.infrastructure import event_store
from payroll_lifecycle.infrastructure.models import EventRecord

pytestmark = pytest.mark.django_db

T0 = datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 2, 1, 9, 0, tzinfo=timezone.utc)
STREAM = event_store.stream_id_for(42)


def _append(events, expected_version):
    return event_store.append(
        stream_id=STREAM,
        company_id=1,
        actor_id=5,
        events=events,
        expected_version=expected_version,
        occurred_at=T1,
    )


def test_append_numbers_the_events_after_the_expected_version():
    first = _append([PayrollClosed(closed_at=T0)], expected_version=0)
    second = _append([PayrollReopened(reopened_at=T1), PayrollClosed(closed_at=T1)], 1)

    assert [r.version for r in first + second] == [1, 2, 3]
    loaded = event_store.load_stream(STREAM)
    assert [r.event for r in loaded] == [
        PayrollClosed(closed_at=T0),
        PayrollReopened(reopened_at=T1),
        PayrollClosed(closed_at=T1),
    ]
    assert loaded[0].global_position < loaded[1].global_position < loaded[2].global_position
    assert (loaded[0].company_id, loaded[0].actor_id) == (1, 5)


def test_a_stale_expected_version_is_a_conflict_and_appends_nothing():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)

    with pytest.raises(ConcurrencyConflictError):
        _append([PayrollClosed(closed_at=T1)], expected_version=0)

    # The savepoint kept the outer transaction usable.
    assert len(event_store.load_stream(STREAM)) == 1


def test_streams_are_independent():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)
    event_store.append(
        stream_id=event_store.stream_id_for(43),
        company_id=1,
        actor_id=None,
        events=[PayrollClosed(closed_at=T0)],
        expected_version=0,
        occurred_at=T1,
    )
    assert [s for s, _ in event_store.iter_streams()] == ["payroll-42", "payroll-43"]


def test_a_stored_event_cannot_be_saved_again():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)
    record = EventRecord.objects.get()
    record.event_type = "Tampered"
    with pytest.raises(RuntimeError, match="append-only"):
        record.save()


def test_a_stored_event_cannot_be_deleted_through_the_model():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)
    with pytest.raises(RuntimeError, match="append-only"):
        EventRecord.objects.get().delete()


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE payroll_lifecycle_eventrecord SET event_type = 'Tampered'",
        # Raw SQL skips the ORM's PROTECT check from the outbox: only the
        # trigger stands in the way.
        "DELETE FROM payroll_lifecycle_eventrecord",
    ],
    ids=["update", "delete"],
)
def test_the_database_trigger_rejects_changes_that_skip_the_orm(sql):
    _append([PayrollClosed(closed_at=T0)], expected_version=0)

    with pytest.raises(DatabaseError, match="append-only"):
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(sql)

    assert EventRecord.objects.get().event_type == "PayrollClosed"


def test_a_bulk_update_through_the_orm_is_rejected_too():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)
    with pytest.raises(DatabaseError, match="append-only"):
        with transaction.atomic():
            EventRecord.objects.update(event_type="Tampered")


def test_a_bulk_delete_through_the_orm_is_stopped_by_the_outbox():
    _append([PayrollClosed(closed_at=T0)], expected_version=0)
    with pytest.raises(ProtectedError):
        EventRecord.objects.all().delete()
    assert EventRecord.objects.count() == 1
