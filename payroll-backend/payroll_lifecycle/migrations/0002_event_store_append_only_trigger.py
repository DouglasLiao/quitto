"""
Make the event store append-only at the database level (ADR 0018).

`EventRecord.save()`/`delete()` already refuse, but `QuerySet.update()`,
`QuerySet.delete()`, the admin and raw SQL skip them. This trigger rejects any
UPDATE or DELETE on the table, whoever issues it. TRUNCATE (the test runner's
flush) and dropping the table (`migrate payroll_lifecycle zero`) still work.
"""

from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION payroll_lifecycle_reject_event_change()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'payroll_lifecycle_eventrecord is append-only (% refused)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER payroll_lifecycle_eventrecord_append_only
BEFORE UPDATE OR DELETE ON payroll_lifecycle_eventrecord
FOR EACH ROW EXECUTE FUNCTION payroll_lifecycle_reject_event_change();
"""

BACKWARD = """
DROP TRIGGER IF EXISTS payroll_lifecycle_eventrecord_append_only ON payroll_lifecycle_eventrecord;
DROP FUNCTION IF EXISTS payroll_lifecycle_reject_event_change();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("payroll_lifecycle", "0001_initial"),
    ]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
