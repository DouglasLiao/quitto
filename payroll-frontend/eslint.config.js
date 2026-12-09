import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import tseslint from 'typescript-eslint'
import prettier from 'eslint-plugin-prettier'
import jsxA11y from 'eslint-plugin-jsx-a11y'
import eslintConfigPrettier from 'eslint-config-prettier'

export default tseslint.config(
  { ignores: ['dist', 'coverage', 'test-results', 'playwright-report'] },
  {
    extends: [
      js.configs.recommended,
      ...tseslint.configs.recommended,
      // Travar a acessibilidade no lint: o app tinha 14 IconButton só-ícone e
      // UM aria-label em todo o código (F-07). Sem regra, regride de novo.
      jsxA11y.flatConfigs.recommended,
    ],
    files: ['**/*.{ts,tsx}'],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    plugins: {
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
      prettier,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': [
        'warn',
        { allowConstantExport: true },
      ],
      'prettier/prettier': 'error',
      // Religado: os 13 `as any` do código foram removidos (F-15) e a maioria
      // descartava tipagens que já estavam corretas. Deixar a regra off foi o
      // que permitiu que aparecessem sem ninguém notar.
      '@typescript-eslint/no-explicit-any': 'error',
      // MUI renderiza o <label> real via prop `label`; o plugin não enxerga
      // essa ligação e acusa falso positivo em todo TextField/Select.
      'jsx-a11y/label-has-associated-control': 'off',
    },
  },
  {
    // Exceção de escopo, não supressão de defeito.
    //
    // jsx-a11y/no-autofocus protege contra autofocus que desorienta o usuário
    // no meio de uma página cheia de conteúdo. As páginas de autenticação são
    // o caso oposto: existem só para o formulário, e o campo focado é o
    // primeiro dele. Focá-lo é o comportamento esperado e poupa um Tab a quem
    // navega por teclado.
    //
    // A regra continua ativa em todo o resto do app.
    files: ['src/features/auth/pages/*.tsx'],
    rules: { 'jsx-a11y/no-autofocus': 'off' },
  },
  eslintConfigPrettier
)
