"""
Data migration for task T-06: fill in `Payroll.reference_date` from
`Payroll.reference_month` on the payrolls that already exist.

Why
---
`reference_month` is a `CharField("MM/YYYY")` and, used as `ordering`, it sorts
as text: `['12/2025', '11/2025', '02/2026', '01/2026']`. Any payroll listing
that crossed a year boundary came out in the wrong order. `reference_date`
stores the first day of the month and becomes the ordering key.

Rows affected
-------------
Every row of `site_manage_payroll` whose `reference_date` is null - that is,
every row that exists when this migration is deployed.

Reversibility
-------------
The reverse operation is a no-op: reverting 0004 drops the whole column, and
`reference_month` - the public field, which is the source of truth - is **never
touched** here, forwards or backwards. No data can be lost.

A note on the parsing
---------------------
The conversion is reimplemented here on purpose, rather than importing
`site_manage.domain.payroll_calculator.reference_month_to_date`. Data migrations
must stay reproducible even after the application code changes: importing app
code into a migration is exactly how one breaks months later.
"""

import logging
from datetime import date

from django.db import migrations

logger = logging.getLogger(__name__)

BATCH = 500


def _parse(reference_month):
    """"MM/YYYY" or "YYYY-MM" -> date(year, month, 1). None when unreadable."""
    if not reference_month or not isinstance(reference_month, str):
        return None

    text = reference_month.strip()
    try:
        if "/" in text:
            month_str, year_str = text.split("/")
        elif "-" in text:
            year_str, month_str = text.split("-")
        else:
            return None
        month, year = int(month_str), int(year_str)
    except (ValueError, TypeError):
        return None

    if not 1 <= month <= 12 or not 1900 <= year <= 2999:
        return None

    return date(year, month, 1)


def backfill(apps, schema_editor):
    Payroll = apps.get_model("site_manage", "Payroll")

    pending = Payroll.objects.filter(reference_date__isnull=True).only(
        "id", "reference_month", "reference_date"
    )

    updated, unreadable = 0, []
    batch = []

    for payroll in pending.iterator(chunk_size=BATCH):
        derived = _parse(payroll.reference_month)
        if derived is None:
            unreadable.append(payroll.id)
            continue
        payroll.reference_date = derived
        batch.append(payroll)
        if len(batch) >= BATCH:
            Payroll.objects.bulk_update(batch, ["reference_date"])
            updated += len(batch)
            batch = []

    if batch:
        Payroll.objects.bulk_update(batch, ["reference_date"])
        updated += len(batch)

    logger.info("T-06 backfill: %s payrolls had reference_date filled in", updated)

    if unreadable:
        # Does not abort the deploy: the payroll keeps a null reference_date and
        # shows up at the top of DESC listings, which is visible and fixable.
        # Aborting would leave the database with the column unfilled and no
        # clue as to why.
        logger.warning(
            "T-06 backfill: %s payroll(s) with an unreadable reference_month "
            "kept a null reference_date. IDs: %s",
            len(unreadable),
            unreadable,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("site_manage", "0004_payroll_reference_date"),
    ]

    operations = [
        migrations.RunPython(backfill, reverse_code=migrations.RunPython.noop),
    ]
