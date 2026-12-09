import type { PaletteMode, PaletteOptions } from '@mui/material'
import { common, indigo, slate } from '../tokens'

/**
 * Semantic color roles, per mode.
 *
 * Values match what was in `theme.ts`, now expressed via tokens instead of
 * raw hex literals.
 */
export const buildPalette = (mode: PaletteMode): PaletteOptions => {
  const isLight = mode === 'light'

  return {
    mode,
    primary: {
      main: isLight ? indigo[600] : indigo[500],
      light: indigo[400],
      contrastText: common.white,
    },
    secondary: {
      main: isLight ? slate[800] : slate[50],
    },
    background: {
      default: isLight ? slate[50] : slate[950],
      paper: isLight ? common.white : slate[900],
    },
    text: {
      primary: isLight ? slate[900] : slate[50],
      secondary: isLight ? slate[500] : slate[400],
    },
    divider: isLight ? slate[200] : slate[800],
    // Used by the selected sidebar item.
    action: {
      selected: isLight ? indigo[50] : 'rgba(99, 102, 241, 0.16)',
    },
  }
}
