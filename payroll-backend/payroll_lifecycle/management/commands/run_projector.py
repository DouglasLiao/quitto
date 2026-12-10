"""
manage.py run_projector - the asynchronous projector worker (ADR 0018, phase 2).

Polls the outbox and projects pending events into the timeline. Run as its own
process (the `lifecycle-projector` compose service, profile `lifecycle`).

    run_projector              loop until SIGTERM/SIGINT
    run_projector --once       one drain, then exit (cron, tests, debugging)
    run_projector --stats      print the backlog and exit

Several workers may run at once: claims use FOR UPDATE SKIP LOCKED.
"""

import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from payroll_lifecycle.application.projections.async_projector import (
    drain,
    process_batch,
)
from payroll_lifecycle.application.queries.selectors import outbox_stats


class Command(BaseCommand):
    help = "Project pending payroll lifecycle events (the outbox) into the timeline."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Drain once and exit.")
        parser.add_argument("--stats", action="store_true", help="Print the backlog and exit.")
        parser.add_argument("--batch-size", type=int, default=100)
        parser.add_argument(
            "--interval", type=float, default=1.0, help="Seconds to sleep when idle."
        )

    def handle(self, *args, **options):
        if options["stats"]:
            self._print_stats()
            return
        if options["once"]:
            processed = drain(batch_size=options["batch_size"])
            self.stdout.write(f"Projected {processed} events.")
            return
        self._loop(batch_size=options["batch_size"], interval=options["interval"])

    def _print_stats(self):
        stats = outbox_stats()
        lag = (
            f"{(timezone.now() - stats.oldest_pending_at).total_seconds():.1f}s"
            if stats.oldest_pending_at
            else "0s"
        )
        self.stdout.write(f"pending={stats.pending} parked={stats.parked} lag={lag}")

    def _loop(self, *, batch_size: int, interval: float):
        stopping = False

        def stop(signum, frame):
            nonlocal stopping
            stopping = True

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        self.stdout.write("run_projector: started")
        while not stopping:
            close_old_connections()  # a long-lived process must not keep a dead connection
            result = process_batch(batch_size=batch_size)
            if result.claimed:
                self.stdout.write(
                    f"run_projector: processed={result.processed} failed={result.failed}"
                )
            if result.claimed < batch_size:
                time.sleep(interval)
        self.stdout.write("run_projector: stopped")
