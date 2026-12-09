# 0006 — Feature-first frontend and the hook naming rule

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

The frontend (`payroll-frontend`, React + Vite + TypeScript) was organized by
file type (folders such as `services/`, `components/`, `pages/` at the root of
`src/`). As the product grew, the code for a single feature ended up scattered
across several folders, which made navigation and maintenance harder.

## Decision

Adopt a **feature-first** layout in `src/`:

- `src/features/{auth,dashboard,payroll,providers,admin,reports,settings}/` —
  each feature co-locates its own `api/`, `components/`, `hooks/` and `pages/`.
  The `payroll` feature also has `calculations/`; `auth` has `context/`.
- `src/shared/{api,components,contexts,hooks,layouts,pages,types,utils}/` —
  generic UI and cross-cutting helpers. The base axios instance is
  `src/shared/api/client.ts`.
- Entry files stay at the root of `src/`: `App.tsx`, `main.tsx`, `App.css`,
  `index.css`.
- Imports use the TypeScript path alias `src/...`.

**Hook naming rule:** the `use*` prefix is reserved for **real React hooks**. A
pure calculation previously misnamed `usePayrollCalculations` was renamed to
`calculatePayroll` in
`features/payroll/calculations/payrollCalculations.ts`.

## Consequences

- A feature's code stays close together and cohesive; what is genuinely shared
  moves to `shared/` as a conscious decision.
- The `use` prefix now correctly communicates that a symbol takes part in
  React's rules of hooks (it cannot be called conditionally, and so on), which
  stops pure utilities from being mistaken for hooks.
- It takes discipline to decide what is "feature-local" versus "shared".

## Alternatives considered

- **Keeping the type-based layout (`services/`, `components/`…):** rejected; it
  scatters a feature and gets worse with scale.
- **A package monorepo per feature:** rejected as excessive for the current
  size; folders under `features/` are enough.
