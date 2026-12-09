# 0003 — Test organization in a `tests/` package

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

The `site_manage` app had both a `tests.py` module at its root **and** a
`tests/` package. In Python/Django, the file `tests.py` and the package `tests/`
occupy the same name, `site_manage.tests`; the module shadowed the package, so
test discovery never ran the contents of the `tests/` package. Worse, the
shadowing `tests.py` targeted an API contract that had already been removed.

## Decision

- Each app's tests live **only in its `tests/` package** (e.g.
  `site_manage/tests/` and `users/tests/`).
- The shadowing `site_manage/tests.py` was removed.
- No app may have both `tests.py` and `tests/`.

## Consequences

- Test discovery works again; the tests in the `tests/` package are collected
  and run.
- Removing the shadowing exposed a pre-existing failure that had been masked
  (see the "Known issues" section in `ARCHITECTURE.md` —
  `test_config_integration.py::test_get_configuration`). No behaviour changed;
  the failure merely stopped being invisible.

## Alternatives considered

- **Keeping `tests.py` and renaming the package:** rejected; the community
  standard is one `tests/` package per app once there are several test files.
- **Keeping both and adjusting discovery:** rejected; the name collision is
  inherent and confusing.
