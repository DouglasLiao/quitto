# OpenAI / Codex — Quitto

Follow [`README.md`](README.md): the hard rules and the verification commands
apply to every agent.

Codex-specific notes:

- Backend tooling: Python 3.12, Django 5.2, DRF, Ruff
  (`select = ["E4", "E7", "E9", "F"]`, line length 88).
- Frontend tooling: React 19, TypeScript strict, MUI v7 +
  `@payroll/design-system`, TanStack Query (`shared/api/queryKeys.ts`),
  `react-intl`, Prettier + ESLint (`jsx-a11y`).
