"""
Persistence of the event-sourced lifecycle (ADR 0018).

- `EventRecord` is the event store: the WRITE side and the source of truth.
  Append-only, enforced three times: `save()` refuses updates, `delete()`
  raises, and a PostgreSQL trigger (migration 0002) rejects UPDATE and DELETE.
- `OutboxMessage` is the transactional outbox (phase 2): one row per event,
  written in the same transaction as the event, consumed by the asynchronous
  projector (`manage.py run_projector`).
- `PayrollTimelineEntry` is a READ model: derived, disposable, rebuilt from the
  events by `manage.py rebuild_projections`.

Neither table has a foreign key to `Payroll` or `Company`: the history
outlives a deleted draft, and the event store does not cascade.
"""

from django.db import models


class EventRecord(models.Model):
    """One stored event. `id` is the global order, used to replay everything."""

    stream_id = models.CharField(max_length=64)
    version = models.PositiveIntegerField()
    event_type = models.CharField(max_length=64)
    schema_version = models.PositiveSmallIntegerField(default=1)
    payload = models.JSONField()
    company_id = models.BigIntegerField(db_index=True)
    actor_id = models.BigIntegerField(null=True, blank=True)
    occurred_at = models.DateTimeField()

    class Meta:
        db_table = "payroll_lifecycle_eventrecord"
        ordering = ["id"]
        constraints = [
            # Optimistic concurrency: two writers that read the same version
            # cannot both append the next one.
            models.UniqueConstraint(
                fields=["stream_id", "version"], name="event_stream_version_unique"
            ),
        ]

    def __str__(self):
        return f"{self.stream_id}@{self.version} {self.event_type}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("the event store is append-only: events are never updated")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("the event store is append-only: events are never deleted")


class OutboxMessage(models.Model):
    """
    "This event still has to reach the asynchronous projections."

    Written by `event_store.append` in the event's own transaction, so an
    event can never exist without its message, nor a message without its
    event. Delivery is at least once: the projector marks a message processed
    only after projecting it, and projecting twice is harmless.
    """

    event = models.OneToOneField(
        EventRecord, on_delete=models.PROTECT, related_name="outbox_message"
    )
    created_at = models.DateTimeField()
    processed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    # The exception class only: no message text, which could carry data.
    last_error = models.CharField(max_length=100, blank=True)

    class Meta:
        db_table = "payroll_lifecycle_outboxmessage"
        ordering = ["id"]
        indexes = [
            models.Index(
                fields=["id"],
                condition=models.Q(processed_at__isnull=True),
                name="outbox_pending",
            ),
        ]

    def __str__(self):
        state = "processed" if self.processed_at else f"pending ({self.attempts} attempts)"
        return f"outbox {self.event_id}: {state}"


class PayrollTimelineEntry(models.Model):
    """One line of a payroll's history, projected from one event."""

    event = models.OneToOneField(
        EventRecord, on_delete=models.PROTECT, related_name="timeline_entry"
    )
    payroll_id = models.BigIntegerField()
    company_id = models.BigIntegerField()
    version = models.PositiveIntegerField()
    event_type = models.CharField(max_length=64)
    status_after = models.CharField(max_length=20)
    actor_id = models.BigIntegerField(null=True, blank=True)
    occurred_at = models.DateTimeField()

    class Meta:
        db_table = "payroll_lifecycle_timelineentry"
        ordering = ["payroll_id", "version"]
        indexes = [
            models.Index(fields=["company_id", "payroll_id"], name="timeline_company_payroll"),
        ]

    def __str__(self):
        return f"payroll {self.payroll_id} v{self.version} {self.event_type}"
