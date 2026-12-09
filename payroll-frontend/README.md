# React + TypeScript + Vite

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Babel](https://babeljs.io/) (or [oxc](https://oxc.rs) when used in [rolldown-vite](https://vite.dev/guide/rolldown)) for Fast Refresh
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/) for Fast Refresh

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the ESLint configuration

If you are developing a production application, we recommend updating the configuration to enable type-aware lint rules:

```js
export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      // Other configs...

      // Remove tseslint.configs.recommended and replace with this
      tseslint.configs.recommendedTypeChecked,
      // Alternatively, use this for stricter rules
      tseslint.configs.strictTypeChecked,
      // Optionally, add this for stylistic rules
      tseslint.configs.stylisticTypeChecked,

      // Other configs...
    ],
    languageOptions: {
      parserOptions: {
        project: ['./tsconfig.node.json', './tsconfig.app.json'],
        tsconfigRootDir: import.meta.dirname,
      },
      // other options...
    },
  },
])
```

You can also install [eslint-plugin-react-x](https://github.com/Rel1cx/eslint-react/tree/main/packages/plugins/eslint-plugin-react-x) and [eslint-plugin-react-dom](https://github.com/Rel1cx/eslint-react/tree/main/packages/plugins/eslint-plugin-react-dom) for React-specific lint rules:

```js
// eslint.config.js
import reactX from 'eslint-plugin-react-x'
import reactDom from 'eslint-plugin-react-dom'

export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      // Other configs...
      // Enable lint rules for React
      reactX.configs['recommended-typescript'],
      // Enable lint rules for React DOM
      reactDom.configs.recommended,
    ],
    languageOptions: {
      parserOptions: {
        project: ['./tsconfig.node.json', './tsconfig.app.json'],
        tsconfigRootDir: import.meta.dirname,
      },
      // other options...
    },
  },
])
```

---

## Rodando os testes

```bash
npm run test:unit        # Vitest, single run
npm run test:coverage    # with coverage gate (thresholds in vitest.config.ts)
npm run lint             # ESLint (includes Prettier and jsx-a11y)
npm run build            # tsc -b + vite build
```

### Windows Gotcha: Drive Letter Casing Matters

In **Git Bash**, `cd /d/Documentos/.../payroll-frontend` makes Node resolve the
directory as `d:/...` (lowercase). With that, **Vitest 4 reports zero tests**
for all files, with the misleading message:

```
❯ src/.../some.test.ts (0 test)
Error: No test suite found in file ...
```

There is nothing wrong with the tests. Use one of these forms:

```bash
cd D:/Documentos/Estudos/quitto/payroll-frontend   # Uppercase D
```

```powershell
Set-Location D:\Documentos\Estudos\quitto\payroll-frontend   # PowerShell
```

CI runs on Linux and is unaffected. This caused a misdiagnosis during the audit
— see F-01 in [`docs/audit/FRONTEND_AUDIT.md`](../docs/audit/FRONTEND_AUDIT.md).

### Tests Requiring the Full Stack

`npm run test:component` (Cypress) and `npm run test:e2e` (Playwright) require a
browser and, for e2e, a running backend. They are not part of `frontend-ci.yml`.
