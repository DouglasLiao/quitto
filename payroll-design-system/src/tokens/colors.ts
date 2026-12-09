/**
 * Design tokens — primitive colors.
 *
 * Single source of truth for raw values. Nothing outside `tokens/` and `theme/`
 * should reference a hex literal: apps consume only semantic theme roles
 * (`primary.main`, `text.secondary`, `divider`, ...).
 *
 * Before refactoring, the same pair of hexes appeared 8 times inside
 * `theme.ts` (once per typography variant) — finding F-04 of the 2026-12
 * frontend audit.
 *
 * The scale is Tailwind Slate + Indigo, matching the original values in the
 * project. Preserved verbatim to avoid changing brand identity.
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
