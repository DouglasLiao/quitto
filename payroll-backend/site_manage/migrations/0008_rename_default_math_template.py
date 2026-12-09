"""
Data migration: rename the system's default `PayrollMathTemplate` from the
historical Portuguese name to English.

Why
---
The project moved to English. Migration
`0006_default_payroll_math_template` is already applied, so its seeded data is
left exactly as recorded (see the "NOTE ON THE NAME" section there); this
migration is the single place that moves that row to English. Keeping it here
means a fresh database and an existing one converge on the same state.

Rows affected
-------------
At most **one** row of `site_manage_payrollmathtemplate`: the one flagged
`is_default` whose name is still the old value. `name` is unique, so the
rename is skipped when a row called "Default" already exists - running this
twice changes nothing.

Only `name` and `description` change. None of the percentages are touched, so
no payroll calculation can change its result.

Reversibility
-------------
Fully reversible: the reverse operation restores the previous name and
description.
"""

import logging

from django.db import migrations

logger = logging.getLogger(__name__)

OLD_NAME = "Padrão"
NEW_NAME = "Default"

OLD_DESCRIPTION = "Template padrão inalterável do sistema."
NEW_DESCRIPTION = "The system's immutable default template."


def _rename(apps, from_name, to_name, from_description, to_description):
    PayrollMathTemplate = apps.get_model("site_manage", "PayrollMathTemplate")

    if PayrollMathTemplate.objects.filter(name=to_name).exists():
        logger.info("A template named %r already exists; nothing to do", to_name)
        return

    template = PayrollMathTemplate.objects.filter(
        name=from_name, is_default=True
    ).first()
    if template is None:
        logger.info("No default template named %r to rename", from_name)
        return

    template.name = to_name
    fields = ["name"]
    if template.description == from_description:
        template.description = to_description
        fields.append("description")
    template.save(update_fields=fields)
    logger.info("Default template renamed from %r to %r", from_name, to_name)


def forwards(apps, schema_editor):
    _rename(apps, OLD_NAME, NEW_NAME, OLD_DESCRIPTION, NEW_DESCRIPTION)


def backwards(apps, schema_editor):
    _rename(apps, NEW_NAME, OLD_NAME, NEW_DESCRIPTION, OLD_DESCRIPTION)


class Migration(migrations.Migration):

    dependencies = [
        ("site_manage", "0007_translate_labels_to_english"),
    ]

    operations = [
        migrations.RunPython(forwards, reverse_code=backwards),
    ]
