import { createTheme, type PaletteMode } from '@mui/material'
import { radius } from '../tokens'
import { buildPalette } from './palette'
import { buildTypography } from './typography'
import { buildComponents } from './components'

/**
 * Tema único das aplicações (payroll-frontend e payroll-landing-page).
 *
 * Antes era um único `theme.ts` de 139 linhas com hex repetidos; agora é
 * composto a partir de `tokens/` + palette + typography + components.
 * O resultado para os consumidores é idêntico: `getTheme(mode)`.
 */
export const getTheme = (mode: PaletteMode) =>
  createTheme({
    palette: buildPalette(mode),
    typography: buildTypography(mode),
    shape: { borderRadius: radius.base },
    components: buildComponents(mode),
  })
