# 0004 — A single seeder via management command

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

There were two ways to populate the database with test data: a standalone script
(`seed_db_script.py`) and a Django management command (`populate_db`). Keeping
two seeders in parallel causes data divergence, confusion about which one is
canonical, and the risk that one of them goes stale.

## Decision

Seeding the database is done **exclusively** by the management command
`manage.py populate_db`, located at
`site_manage/management/commands/populate_db.py`.

- The duplicated standalone script `seed_db_script.py` was removed.
- `recreate_db.sh` invokes the command (`manage.py populate_db`).

## Consequences

- A single source of truth for seed data.
- Natural integration with Django (access to the ORM, settings and app registry
  without manual bootstrapping).
- Any database-recreation automation must call the command, not a loose script.

## Alternatives considered

- **Keeping the standalone script:** rejected; it duplicates logic and steps
  outside Django's lifecycle.
- **Fixtures (`loaddata`):** not adopted for now; the command allows procedural
  logic (relationships, calculations) that static fixtures express poorly.
