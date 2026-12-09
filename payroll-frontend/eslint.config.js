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
      // Enforce accessibility in lint: the app had 14 icon-only IconButtons
      // and ONE aria-label across the entire codebase (F-07). Without this rule, it regresses.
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
      // Re-enabled: all 13 `as any` casts were removed (F-15), and most
      // discarded types that were already correct. Leaving it off allowed them
      // to appear unnoticed.
      '@typescript-eslint/no-explicit-any': 'error',
      // MUI renders the actual <label> via the `label` prop; the plugin does
      // not see this link and flags false positives on every TextField/Select.
      'jsx-a11y/label-has-associated-control': 'off',
    },
  },
  {
    // Scope exception, not defect suppression.
    //
    // jsx-a11y/no-autofocus guards against autofocus that disorients users in
    // the middle of a content-heavy page. Auth pages are the opposite case:
    // they exist solely for the form, and the focused field is the first one.
    // Focusing it is expected behavior and saves keyboard users one Tab press.
    //
    // The rule remains active across the rest of the app.
    files: ['src/features/auth/pages/*.tsx'],
    rules: { 'jsx-a11y/no-autofocus': 'off' },
  },
  eslintConfigPrettier
)
