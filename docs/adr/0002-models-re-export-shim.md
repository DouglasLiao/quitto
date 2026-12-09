# 0002 — `models.py` as an explicit re-export shim

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

In the layered structure (see ADR 0001) the ORM models moved to
`<app>/infrastructure/models.py`. Django, however, expects by convention that an
app's models are discovered from `<app>/models.py`, both to derive the
`app_label` and so that migrations and the admin work without extra
configuration.

## Decision

Each layered app keeps a `models.py` at its root as a **re-export shim**: a thin
file that explicitly imports the models from `infrastructure/models.py` and
relists them in `__all__`.

- `site_manage/models.py` re-exports the models from
  `site_manage/infrastructure/models.py`.
- `users/models.py` re-exports the models from `users/infrastructure/models.py`.

The imports are **explicit** (no `import *`) and `__all__` declares the public
surface. In addition, each `AppConfig.ready()` imports `infrastructure.models`
to make sure Django's model registry finds them.

## Consequences

- Django's default `app_label` and compatibility with migrations/admin are kept,
  without setting `label`/`app_label` by hand.
- The infrastructure layer stays separate from the framework convention:
  domain/application code imports from `<app>.models` without knowing the
  physical location.
- Cost: there is one extra file per app that must be kept in sync when a model is
  added or removed.

## Alternatives considered

- **Defining the models directly in `<app>/models.py`:** rejected; it violates
  the layer separation of ADR 0001.
- **`from ... import *`:** rejected; it hides the public surface and makes
  linting harder. Explicit imports plus `__all__` were chosen instead.
- **Setting `app_label` manually on the models:** rejected as more verbose and
  more fragile than the shim.
