/**
 * Design tokens — raios, elevação e transições.
 *
 * Valores extraídos de `theme.ts` sem alteração, para que a aparência
 * permaneça idêntica após o split.
 */

export const radius = {
  /** Raio base do tema (MuiButton, MuiListItemButton, inputs). */
  base: 8,
  /** Cartões usam um raio maior, por decisão visual já existente. */
  card: 16,
} as const

export const shadow = {
  card: {
    light:
      '0px 4px 6px -1px rgba(0, 0, 0, 0.1), 0px 2px 4px -1px rgba(0, 0, 0, 0.06)',
    dark: '0px 4px 6px -1px rgba(0, 0, 0, 0.5), 0px 2px 4px -1px rgba(0, 0, 0, 0.3)',
  },
  cardHover: {
    light:
      '0px 10px 15px -3px rgba(0, 0, 0, 0.1), 0px 4px 6px -2px rgba(0, 0, 0, 0.05)',
    dark: '0px 10px 15px -3px rgba(0, 0, 0, 0.5), 0px 4px 6px -2px rgba(0, 0, 0, 0.3)',
  },
} as const

export const transition = {
  card: 'transform 0.2s ease-in-out, box-shadow 0.2s ease-in-out',
} as const
