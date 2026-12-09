# 0008 — Chronological payroll ordering via a derived field

- **Status:** Accepted
- **Date:** 2026-12-09
- **Task:** T-06 of [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md)

## Context

`Payroll.reference_month` is a `CharField(max_length=7)` in the format
`"MM/YYYY"`, and it was used directly in
`Meta.ordering = ["-reference_month", ...]` and in `PayrollListAPIView`.

Text sorts as text. Measured in the audit, for the months 01/2026, 02/2026,
11/2025 and 12/2025 in descending order:

```
['12/2025', '11/2025', '02/2026', '01/2026']
```

December 2025 showed up as the most recent payroll, ahead of February 2026.
**Every payroll listing that crossed a year boundary came out in the wrong
order** — and the system keeps 14 months of history.

`reference_month` is part of the public API contract: the frontend displays it,
filters by it, and sends it on creation. It is also half of the
`unique_together` `("provider", "reference_month")`.

## Decision

Add a **derived, indexed, internal** field:

```python
reference_date = models.DateField(null=True, blank=True, editable=False, db_index=True)
```

- It stores the first day of the reference month (`01/2026` →
  `date(2026, 1, 1)`).
- It becomes the ordering key: `ordering = ["-reference_date", "provider__name"]`,
  backed by a composite index `["-reference_date", "provider"]`.
- It is derived in exactly one place — `_calculate_payroll_values`, which both
  `create_payroll` and `recalculate_payroll` go through — via
  `site_manage.domain.payroll_calculator.reference_month_to_date`. Creation and
  recalculation cannot diverge.
- **It is not exposed in the API.** `PayrollSerializer` declares its fields
  explicitly, so the payload did not change. A test locks that down.
- Existing data is filled in by the data migration
  `0005_backfill_payroll_reference_date`, which is reversible (the reverse is a
  no-op; the column disappears when `0004` is reverted) and which **never
  touches `reference_month`**.

`reference_month` remains the public field and the source of truth;
`unique_together` still applies to it.

## Consequences

- **The order of payroll listings changed** — from wrong to right. It is a
  visible behaviour change, approved explicitly together with the authorization
  of F2.
- Two columns represent the same information. Divergence is only possible
  through a direct database write, outside the service; there is an invariant
  test (`reference_date == reference_month_to_date(reference_month)`).
- A row with an unreadable `reference_month` keeps a null `reference_date` and,
  in `DESC`, appears at the top of the listing — visible and fixable. The
  migration logs the IDs instead of aborting the deploy.
- `payroll_filter()` still orders by `-created_at`, which was already
  chronological; it was not changed.
- The dashboard's monthly aggregation still uses
  `.order_by("reference_month", ...)`, which affects the **insertion order** of
  the `monthly_aggregation` dictionary. The `trends` computations already sorted
  correctly by (year, month), so there is no wrong value. This is left to task
  T-17, which owns the dashboard.

## Alternatives considered

- **Ordering with `Substr`/`Cast` over the `CharField`:** rejected. It needs no
  migration, but the expression prevents index use on every paginated listing.
- **Changing the type of `reference_month` to `DateField`:** rejected. It would
  break the API contract, the `unique_together` and every frontend filter.
- **Sorting in Python after fetching:** rejected. Incompatible with pagination:
  it would only sort the current page.
