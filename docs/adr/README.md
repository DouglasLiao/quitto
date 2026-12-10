# Architecture Decision Records (ADRs)

This directory records the architectural decisions of the **Quitto** monorepo.
Each ADR documents a decision that was taken, the context that motivated it, its
consequences and the alternatives that were rejected. For the architectural
overview, see [`../../ARCHITECTURE.md`](../../ARCHITECTURE.md).

## Index

| # | Title | Summary |
|---|-------|---------|
| [0001](0001-backend-layered-structure.md) | Backend layered structure | DDD/CQRS per app; `domain/` only where there is real logic; trivial apps stay flat. |
| [0002](0002-models-re-export-shim.md) | `models.py` as a re-export shim | `models.py` explicitly re-exports the models from `infrastructure/models.py`, preserving Django's `app_label`. |
| [0003](0003-test-organization.md) | Test organization | Tests live only in each app's `tests/` package; the `tests.py` that shadowed the package was removed. |
| [0004](0004-single-seeder-via-management-command.md) | A single seeder | Seeding only via `manage.py populate_db`; the duplicated standalone script was removed. |
| [0005](0005-cross-cutting-concerns-in-infrastructure.md) | Cross-cutting concerns in `infrastructure/` | Auth, pagination, permissions and signals moved to `site_manage/infrastructure/` (pagination later to `core/`, 0017). |
| [0006](0006-frontend-feature-first.md) | Feature-first frontend | `src/features/` + `src/shared/`; `use*` reserved for real hooks. |
| [0007](0007-encrypted-reset-token-for-email-worker.md) | Encrypted reset token for the worker | The reset token is encrypted (Fernet) in the Redis event; the database stores only the hash. |
| [0008](0008-chronological-ordering-by-derived-field.md) | Chronological ordering via a derived field | `Payroll.reference_date` (internal, indexed) orders the payrolls; `reference_month` remains the public field. |
| [0009](0009-domain-boundary-and-dependency-direction.md) | Domain boundary and dependency direction | Payroll configuration moves to `site_manage`; `users` stops importing `site_manage` in its inner layers (injection). |
| [0010](0010-unified-error-envelope-and-drf-generics.md) | Unified error envelope and DRF generics | All errors normalized via `custom_exception_handler` + `error.*` keys; 12 CRUD views converted to DRF generics. |
| [0011](0011-split-settings-package-and-i18n-contract.md) | Split settings package and i18n contract | `core/settings/` split by environment; EN-US codebase with `ptbr.json`/`en.json` via `react-intl`. |
| [0012](0012-query-optimization-and-database-invariants.md) | Query optimization and DB invariants | Constant-query `company_list_filtered()`, selector-based dashboard aggregations, and PostgreSQL `CheckConstraint`s. |
| [0013](0013-database-invariants-validated-at-the-api.md) | DB invariants validated at the API | Constrained fields are validated in serializers (400, not 500); the `net_value >= 0` constraint is withdrawn pending a business decision (N-7). |
| [0014](0014-production-image-and-container-health.md) | Production image and container health | Multi-stage `prod` target with gunicorn + collectstatic; `GET /health/`; compose healthchecks; nginx by service name. |
| [0015](0015-class-based-views-and-tested-openapi-schema.md) | Class-based views, selector reads, tested OpenAPI schema | No ORM in `api/`; auth endpoints as `APIView`s with `throttle_scope`; `spectacular --fail-on-warn` in the suite (0 warnings). |
| [0016](0016-business-rules-out-of-the-api-layer.md) | Business rules out of the API layer | Rules in commands/`domain/`, filters in selectors, no queries in serializers; `users` gets `site_manage` behaviour by injection; `integration.py` only delegates. AST/source guards in the suite. |
| [0017](0017-domain-errors-tenant-scoped-commands-and-session-hardening.md) | Domain errors, tenant-scoped commands, session hardening | `DomainError` mapped centrally (no `try/except` in views); `PayrollService(company=)` with row locks and an explicit state machine; exports in `application/reports/`; refresh from cookie with rotation + blacklist; no personal data in logs; no `Any`. |
| [0018](0018-event-sourced-payroll-lifecycle-study.md) | Event-sourced payroll lifecycle (study) | **Accepted (study), phases 1–2 implemented.** CQRS + ES for the payroll transitions only, in a removable `payroll_lifecycle` app behind a flag; PostgreSQL event store with optimistic concurrency; synchronous status projection; transactional outbox + `run_projector` worker (SKIP LOCKED, idempotent) for the timeline; MongoDB only as an optional phase-3 read model. |

## How to add a new ADR

1. Take the next number in the sequence (`0019-...`), with a short, descriptive
   slug in the file name.
2. Follow the standard format (simplified MADR): **Title**, **Status**
   (Proposed / Accepted / Superseded / Deprecated), **Date**, **Context**,
   **Decision**, **Consequences** and **Alternatives considered**.
3. Document what **is**, not aspirations; describe the real state of the code.
4. Add the matching row to the index table above.
5. When superseding a decision, do not delete the old ADR: mark its status as
   "Superseded by 000X" and reference the new one.
