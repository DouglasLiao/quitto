# 0005 — Cross-cutting concerns live in `infrastructure/`

- **Status:** Accepted; pagination moved to `core/pagination.py` by [0017](0017-domain-errors-tenant-scoped-commands-and-session-hardening.md)
- **Date:** 2026-12-07

## Context

The `site_manage` app kept its cross-cutting concerns (authentication,
pagination, permissions, signals) loose at the app root, mixed in with the app's
configuration. That contradicted the layered structure of ADR 0001, where
technical framework detail belongs to the infrastructure layer.

## Decision

Cross-cutting concerns now live in `site_manage/infrastructure/`:

- `authentication.py` — `JWTCookieAuthentication` (reads the JWT from a cookie
  and from the header).
- `pagination.py` — `CustomPageNumberPagination`.
- `permissions.py` — the DRF permission classes.

> **Update (follow-up):** `signals.py` was **removed**. It held an orphaned
> receiver (which recalculated DRAFT payrolls when a Provider was saved) that was
> never registered in `AppConfig.ready()`. The dead code was deleted rather than
> registered; recalculation stays explicit, through the endpoint.

The dotted-path strings in `core/settings.py` were updated (e.g.
`DEFAULT_PAGINATION_CLASS` and the authentication class now point at
`site_manage.infrastructure.*`), and every importer was adjusted.

## Consequences

- The app root stays lean; framework detail is concentrated in the
  infrastructure layer, consistent with ADR 0001.
- Moving these files requires updating settings and importers together — dotted
  paths in settings are string-based coupling and are not checked by the type
  checker.
- The orphaned `signals.py` (a receiver never registered in
  `AppConfig.ready()`) was removed in a later follow-up; see the note above.

## Alternatives considered

- **Keeping the concerns at the app root:** rejected; inconsistent with the
  infrastructure layer.
- **Creating a separate app for shared concerns:** rejected; these concerns are
  specific to `site_manage`, not global.
