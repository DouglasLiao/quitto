# Database

PostgreSQL 15 (compose `db`; an ephemeral tmpfs `db-test` for the suite).
The models live in `<app>/infrastructure/models.py`, re-exported by
`<app>/models.py` (ADR 0002).

## Invariants enforced by the database

| Table | Constraint | Since |
|---|---|---|
| `site_manage_provider` | `monthly_value >= 0`, `vt_fare >= 0`, `0 <= advance_percentage <= 100` | 0009 |
| `site_manage_payrollconfiguration`, `site_manage_payrollmathtemplate` | overtime/holiday/night-shift `% >= 0`, `0 <= advance_percentage <= 100` | 0009 |
| `site_manage_payroll` | `base_value >= 0` | 0009 |
| `site_manage_payroll` | ~~`net_value >= 0`~~, **withdrawn** in 0010: a negative net is reachable, and how to handle it is a business decision (N-7, ADR 0013) | 0009 → 0010 |
| `site_manage_payroll` | `unique (provider, reference_month)` | initial |

The same ranges are validated in the serializers, so the API answers 400. The
constraints exist for the paths that skip validation: `QuerySet.update()`
(`bulk-vt-fare`), the admin and scripts.

## Ordering

`Payroll.reference_month` (`"MM/YYYY"`) is the public field and the uniqueness
key. Ordering uses `reference_date`, which is indexed and internal.
`PayrollService` derives it whenever it writes a payroll. Rows written any
other way must set it too. Never order by `reference_month`: it sorts as text (ADR 0008).

## Seed data

- The default calculation template is guaranteed by a data migration (0006),
  never by a `GET` (ADR 0009).
- `docker compose exec backend python manage.py populate_db` loads the sample
  data (ADR 0004).

## Migration rules

1. Never edit a migration that has been applied anywhere. Write a new one
   (0010 withdraws a constraint from 0009 instead of editing 0009).
2. Every schema change must be reversible. Prove it with
   `migrate <app> <previous>` followed by `migrate <app>` against a real
   Postgres.
3. Before adding a constraint, audit the existing rows. If any violate it, what
   to do with them is a business decision.
4. CI runs `makemigrations --check --dry-run`: model changes without a
   migration fail the build.
