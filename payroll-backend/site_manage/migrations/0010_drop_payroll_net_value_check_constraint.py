"""
Drop the `net_value >= 0` CHECK constraint added in 0009.

The payroll calculator does not clamp the net value: when absences, lateness,
manual discounts and an advance already paid add up to more than the earnings,
the net value is negative. Before 0009 such a payroll was saved; with the
constraint, `PayrollService.create_payroll` failed with an IntegrityError and
the API answered 500. Whether a negative net should be allowed, clamped to zero
or rejected with a validation error is a business decision (finding N-7 in
TASK_TRACKER.md), so this migration restores the previous behaviour until that
decision is made.

Reversible: `migrate site_manage 0009` adds the constraint back (and fails if
a negative net value has been stored in the meantime, as any CHECK would).
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("site_manage", "0009_monetary_and_percentage_check_constraints"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="payroll",
            name="payroll_net_value_non_negative",
        ),
    ]
