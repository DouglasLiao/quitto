"""
manage.py rebuild_projections - replay the event store into the read models
(ADR 0018).

Throws the timeline away and rebuilds it, and re-projects every payroll's
status, from the events alone. Safe to run any number of times: the result is
always the same, because the read side is derived.
"""

from django.core.management.base import BaseCommand

from payroll_lifecycle.application.projections.projector import rebuild


class Command(BaseCommand):
    help = "Rebuild the payroll lifecycle read models from the event store."

    def handle(self, *args, **options):
        result = rebuild()
        self.stdout.write(
            self.style.SUCCESS(
                f"Replayed {result.events} events from {result.streams} streams; "
                f"{result.statuses_projected} payroll statuses projected."
            )
        )
