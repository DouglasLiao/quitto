# 0013 — Database invariants are validated at the API too; the net value stays unconstrained

- **Status:** Accepted (amends [0012](0012-query-optimization-and-database-invariants.md), decision 3)
- **Date:** 2026-12-09
- **Tasks:** T-21 of [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md)

## Context

Migration `0009_monetary_and_percentage_check_constraints` added PostgreSQL
`CHECK` constraints for money (`>= 0`) and percentages (`0..100` for the
advance, `>= 0` for the premiums). It went in without the two safeguards the
plan required for T-21, and validating it turned up two regressions:

1. **Input mistakes became 500s.** No model field or serializer validated these
   ranges. Before 0009 a negative `monthly_value` or an advance of 150% was
   simply saved. After 0009 PostgreSQL rejected it and the client got an
   `IntegrityError` as an HTTP 500 instead of a field error.
2. **A legitimate payroll became impossible.** `calculate_net_value` does not
   clamp: when absences, lateness, manual discounts and an advance already paid
   exceed the earnings, the net value is negative. With
   `payroll_net_value_non_negative`, `PayrollService.create_payroll` raised an
   `IntegrityError` (HTTP 500) for, e.g., a R$ 3,000 contract with a 40%
   advance, 20 days of absence and R$ 500 of manual discounts. Before 0009 that
   payroll was saved with a negative net value.

The data audit the plan asked for was run against the development database:
700 payrolls, 0 rows violating any constraint.

## Decision

1. **Every constrained field is validated in its serializer** (`ProviderSerializer`,
   `PayrollMathTemplateSerializer`, `PayrollConfigurationSerializer`). An
   out-of-range value is a 400 in the standard envelope, with
   `error.validation_negative_value` or the new
   `error.validation_percentage_out_of_range` in `field_errors`. The database
   constraints stay as the last line of defence for paths that skip validation,
   such as `QuerySet.update()` in `bulk-vt-fare`.
2. **`net_value` is not constrained.** Migration
   `0010_drop_payroll_net_value_check_constraint` removes that one constraint and
   restores the behaviour from before 0009. Whether a negative net should be
   allowed, clamped to zero or rejected with a 400 changes the amount paid, so
   it is a business decision. It is recorded as finding **N-7** and locked by
   `test_payroll_with_discounts_above_earnings_is_created_with_negative_net`.
3. Applied migrations are never edited: 0009 stays as it is, and 0010 is
   reversible.

## Consequences

- **Positive:** the constraints now catch real corruption (bulk updates, the
  admin, scripts) without turning user typos into 500s. The API answers with
  the same envelope and message keys the frontend already translates.
- **Negative:** each range is declared twice, in the model `Meta.constraints`
  and in the serializer. `test_database_invariants.py` pins both sides, so they
  cannot drift silently.
- **Open:** N-7 needs an owner decision. If the answer is "reject", the
  constraint can come back in a new migration together with a 400 in
  `PayrollService`.

## Alternatives considered

- **`MinValueValidator`/`MaxValueValidator` on the model fields:** this would
  produce DRF's natural-language messages instead of `error.*` keys (it breaks
  the ADR 0010 contract) and would add an `AlterField` migration for every
  field.
- **Keep the net value constraint and clamp in the calculator:** this changes
  amounts paid without the owner's approval. Rejected for the same reason as
  N-1 to N-6.
