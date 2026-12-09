# Architecture

This page is an index. The sources of truth are elsewhere:

| Question | Where |
|---|---|
| How are the backend and frontend structured? Which conventions apply? | [`ARCHITECTURE.md`](../../ARCHITECTURE.md) |
| Why was each structural decision taken? | [ADRs 0001–0014](../adr/README.md) |
| What do the business flows and the calculation rules look like? | [`FLOW_AND_FEATURES.md`](../../FLOW_AND_FEATURES.md) |
| What did the audit find, and what did the refactor change? | [`docs/audit/`](../audit/), [`REFACTORING_PLAN.md`](../../REFACTORING_PLAN.md), [`TASK_TRACKER.md`](../../TASK_TRACKER.md) |

## The rules most likely to bite you

These rules are enforced by tests, so breaking them turns CI red:

- `users` must not import `site_manage` in `application/`, `domain/` or
  `infrastructure/` (`users/tests/test_super_admin_stats_contract.py`).
- No imports inside functions in first-party code
  (`core/tests/test_import_hygiene.py`).
- No naive `datetime.now()` in production code
  (`site_manage/tests/test_timezone_awareness.py`).
- Selectors never write (`site_manage/tests/test_read_only_selectors.py`).
