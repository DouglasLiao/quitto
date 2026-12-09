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
npm run test:unit        # Vitest, uma vez
npm run test:coverage    # com gate de cobertura (thresholds em vitest.config.ts)
npm run lint             # ESLint (inclui Prettier e jsx-a11y)
npm run build            # tsc -b + vite build
```

### ⚠️ Armadilha no Windows: a letra do drive importa

No **Git Bash**, `cd /d/Documentos/.../payroll-frontend` faz o Node resolver o
diretório como `d:/...` (minúsculo). Com isso o **Vitest 4 reporta zero
testes**, para todos os arquivos, com a mensagem enganosa:

```
❯ src/.../algum.test.ts (0 test)
Error: No test suite found in file ...
```

Não há nada de errado com os testes. Use uma destas formas:

```bash
cd D:/Documentos/Estudos/quitto/payroll-frontend   # D maiúsculo
```

```powershell
Set-Location D:\Documentos\Estudos\quitto\payroll-frontend   # PowerShell
```

O CI roda em Linux e não é afetado. Este foi o motivo de um diagnóstico errado
durante a auditoria — ver F-01 em [`docs/audit/FRONTEND_AUDIT.md`](../docs/audit/FRONTEND_AUDIT.md).

### Testes que exigem o stack de pé

`npm run test:component` (Cypress) e `npm run test:e2e` (Playwright) precisam de
navegador e, no caso do e2e, do backend rodando. Não entram no
`frontend-ci.yml`.
