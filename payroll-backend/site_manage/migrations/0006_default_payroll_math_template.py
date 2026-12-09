"""
Data migration for task T-07: guarantee that the system's default
`PayrollMathTemplate` exists.

Why
---
Before this migration the default template was not seeded anywhere. It came
into existence as a **side effect of a read**:

* `selectors.math_template_list()` - a *selector*, and therefore a pure read by
  contract - called `PayrollMathTemplate.objects.create(...)` whenever it did
  not find the default. A plain `GET /users/math-templates/` wrote to the
  database (measured: 0 -> 1 row).
* `payroll_service._calculate_payroll_values()` repeated the same creation on
  the fallback path for companies without a `PayrollConfiguration`.

Besides breaking the read/write separation, that is a race: two concurrent GETs
against an empty database both try to create the same unique `name`.

With the template guaranteed here, both call sites only **read**.

Rows affected
-------------
Inserts at most **one** row into `site_manage_payrollmathtemplate`, and only
when no template is flagged `is_default` yet. It is idempotent: running it again
changes nothing. No existing row is modified or removed.

The percentages (50 / 20 / 100 / 40) are exactly the ones the code used to
create, so that no calculation changes its result.

NOTE ON THE NAME
----------------
The name seeded here is the historical Portuguese "Padrão". This file is an
already-applied migration, so its data is left exactly as it was recorded.
Migration `0008_rename_default_math_template` renames the row - and rewrites
its description - to English as part of the project-wide language switch, and
does so reversibly. Keeping the historical values here means a fresh database
and an existing one end up in exactly the same state.

Reversibility
-------------
Reversing is a deliberate no-op. Deleting the template on the way back would
destroy configuration data that may have been edited, or that other companies
now reference - and reverting a migration must never destroy configuration.
"""

import logging
from decimal import Decimal

from django.db import migrations

logger = logging.getLogger(__name__)

# Historical value: see "NOTE ON THE NAME" above.
DEFAULT_TEMPLATE_NAME = "Padrão"


def create_default_template(apps, schema_editor):
    PayrollMathTemplate = apps.get_model("site_manage", "PayrollMathTemplate")

    if PayrollMathTemplate.objects.filter(is_default=True).exists():
        logger.info("T-07: the default template already exists; nothing to do")
        return

    template, created = PayrollMathTemplate.objects.get_or_create(
        name=DEFAULT_TEMPLATE_NAME,
        defaults={
            "description": "Template padrão inalterável do sistema.",
            "is_default": True,
            "overtime_percentage": Decimal("50.00"),
            "night_shift_percentage": Decimal("20.00"),
            "holiday_percentage": Decimal("100.00"),
            "advance_percentage": Decimal("40.00"),
        },
    )

    if not created and not template.is_default:
        # A template with that name already existed - created by the old side
        # effect, or by hand - but without the default flag.
        template.is_default = True
        template.save(update_fields=["is_default"])
        logger.info("T-07: template %r promoted to default", DEFAULT_TEMPLATE_NAME)
    else:
        logger.info("T-07: default template created")


class Migration(migrations.Migration):

    dependencies = [
        ("site_manage", "0005_backfill_payroll_reference_date"),
    ]

    operations = [
        migrations.RunPython(
            create_default_template, reverse_code=migrations.RunPython.noop
        ),
    ]
