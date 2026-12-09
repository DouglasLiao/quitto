# 0012 — Query Optimization, Selector Aggregation, and DB Invariants

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

1. `GET /users/companies/` executed 32 SQL queries for 10 rows due to 3 `SerializerMethodField`s (`admin_count`, `provider_count`, `subscription_end_date`) triggering N+1 queries.
2. `DashboardView` held ~130 lines of ORM aggregation directly in the API layer, and `PayrollStatsAPIView` ran 3 separate `COUNT` queries.
3. Bulk updates (`bulk-vt-fare` via `.update()`) bypass Django model/serializer `clean()` validators, leaving monetary and percentage invariants unprotected at the database level.

## Decision

1. **Annotations & `select_related` (`users/application/queries/selectors.py`):** `company_list_filtered()` uses `select_related("subscription")` and `Count` annotations (`annotated_admin_count`, `annotated_provider_count`), keeping `GET /users/companies/` at a constant **2 queries** regardless of row count. `CompanySerializer` reads the annotations with a fallback for unannotated instances.
2. **Single-Query Conditional Aggregation (`site_manage/application/queries/selectors.py`):** `payroll_stats_for_user()` (1 query) and `dashboard_stats_for_company()` (2 queries) use `Count(..., filter=Q(...))` and `Sum(..., filter=Q(...))`. `dashboard_overview_for_company()` encapsulates monthly aggregation, trends, and recent activity.
3. **Database `CheckConstraint`s (`site_manage/infrastructure/models.py`):** Enforce non-negative monetary values (`monthly_value`, `vt_fare`, `base_value`, `net_value`) and `0 <= pct <= 100` / `pct >= 0` percentage bounds via migration `0009_monetary_and_percentage_check_constraints`.
   > **Amended by [ADR 0013](0013-database-invariants-validated-at-the-api.md):** the `net_value` constraint was withdrawn in migration `0010` (a negative net is reachable and its handling is a business decision, N-7), and every constrained field is now also validated in its serializer so input mistakes return 400 instead of 500.

## Consequences

- **Positive:** Constant query count on company listings and dashboard endpoints; views stay thin; invalid negative amounts or out-of-range percentages are rejected by PostgreSQL even on bulk updates.
- **Negative:** Creating `PayrollConfiguration`, `PayrollMathTemplate`, `Provider`, or `Payroll` rows with negative values in tests will fail with `IntegrityError` unless valid non-negative values are supplied.

## Alternatives considered

- **Application-level caching (Redis) for company counts:** Rejected as premature complexity that introduces cache invalidation bugs when SQL annotations already solve the bottleneck in 2 queries.
