import { createTheme, type PaletteMode } from '@mui/material'
import { radius } from '../tokens'
import { buildPalette } from './palette'
import { buildTypography } from './typography'
import { buildComponents } from './components'

/**
 * Single shared theme for applications (payroll-frontend and payroll-landing-page).
 *
 * Previously a single 139-line `theme.ts` with repeated hex codes; now composed
 * from `tokens/` + palette + typography + components.
 * The output for consumers is identical: `getTheme(mode)`.
 */
export const getTheme = (mode: PaletteMode) =>
  createTheme({
    palette: buildPalette(mode),
    typography: buildTypography(mode),
    shape: { borderRadius: radius.base },
    components: buildComponents(mode),
  })
