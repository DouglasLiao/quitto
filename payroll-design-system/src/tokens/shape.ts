/**
 * Design tokens — radii, elevation, and transitions.
 *
 * Values extracted from `theme.ts` unchanged so appearance stays identical
 * after splitting.
 */

export const radius = {
  /** Base theme radius (MuiButton, MuiListItemButton, inputs). */
  base: 8,
  /** Cards use a larger radius by existing visual design decision. */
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
