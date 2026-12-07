# 0006 — Frontend feature-first e regra de nomenclatura de hooks

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

O frontend (`payroll-frontend`, React + Vite + TypeScript) usava organização por
tipo de arquivo (pastas como `services/`, `components/`, `pages/` na raiz de
`src/`). Com o crescimento do produto, o código de uma mesma funcionalidade
ficava espalhado por várias pastas, dificultando navegação e manutenção.

## Decisão

Adotar organização **feature-first** em `src/`:

- `src/features/{auth,dashboard,payroll,providers,admin,reports,settings}/` —
  cada feature co-localiza seu próprio `api/`, `components/`, `hooks/` e
  `pages/`. A feature `payroll` também tem `calculations/`; `auth` tem
  `context/`.
- `src/shared/{api,components,contexts,hooks,layouts,pages,types,utils}/` — UI
  genérica e helpers transversais. A instância base do axios é
  `src/shared/api/client.ts`.
- Arquivos de entrada permanecem na raiz de `src/`: `App.tsx`, `main.tsx`,
  `App.css`, `index.css`.
- Importações usam o path alias de TypeScript `src/...`.

**Regra de nomenclatura de hooks:** o prefixo `use*` é reservado a **React
hooks reais**. Um cálculo puro antes nomeado incorretamente
`usePayrollCalculations` foi renomeado para `calculatePayroll` em
`features/payroll/calculations/payrollCalculations.ts`.

## Consequências

- Código de uma feature fica próximo e coeso; o que é genuinamente
  compartilhado migra conscientemente para `shared/`.
- O prefixo `use` passa a comunicar corretamente que o símbolo participa das
  regras de hooks do React (não pode ser chamado condicionalmente, etc.),
  evitando confundir utilidades puras com hooks.
- Requer disciplina para decidir o que é "de feature" versus "compartilhado".

## Alternativas consideradas

- **Manter organização por tipo (`services/`, `components/`...):** rejeitado;
  espalha a feature e piora com a escala.
- **Monorepo de pacotes por feature:** rejeitado como excessivo para o tamanho
  atual; pastas em `features/` bastam.
