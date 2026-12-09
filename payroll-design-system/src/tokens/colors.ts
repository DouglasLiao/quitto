/**
 * Design tokens — cores primitivas.
 *
 * Fonte única dos valores crus. Nada fora de `tokens/` e `theme/` deve
 * referenciar um hex: as aplicações consomem apenas os papéis semânticos do
 * tema (`primary.main`, `text.secondary`, `divider`, ...).
 *
 * Antes da refatoração o mesmo par de hex aparecia 8 vezes dentro de
 * `theme.ts` (uma vez por variant de tipografia) — ver F-04 em
 * docs/audit/FRONTEND_AUDIT.md.
 *
 * A escala é a do Tailwind Slate + Indigo, que é a origem dos valores que já
 * estavam no projeto. Preservada exatamente para não mudar a identidade.
 */

export const slate = {
  50: '#F8FAFC',
  200: '#E2E8F0',
  400: '#94A3B8',
  500: '#64748B',
  800: '#1E293B',
  900: '#0F172A',
  950: '#020617',
} as const

export const indigo = {
  50: '#EEF2FF',
  400: '#818CF8',
  500: '#6366F1',
  600: '#4F46E5',
} as const

export const common = {
  white: '#FFFFFF',
} as const
