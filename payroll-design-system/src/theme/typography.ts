import type { PaletteMode, TypographyVariantsOptions } from '@mui/material'
import { fontFamily, fontSize, fontWeight, slate } from '../tokens'

/**
 * Typography variants.
 *
 * **What changed:** `h1`–`h6` no longer declare `color`.
 *
 * Previously, each of the 8 variants embedded `color: isLight ? '#0F172A' : '#F8FAFC'`
 * (finding F-04 of the 2026-12 frontend audit). On headings this was both redundant
 * and harmful: redundant because the value equals `palette.text.primary`, which
 * is already inherited via CssBaseline; harmful because the variant color
 * overrides the prop, so `<Typography variant="h6" color="error">` asked for
 * red and rendered dark gray.
 *
 * Removing them **does not change appearance** (inherited color is identical)
 * and restores the `color` prop behavior.
 *
 * **Intentionally preserved:** `subtitle1`/`subtitle2` keep secondary color.
 * Here the softer tone is an intentional design choice, not an accident, and
 * removing it would darken 23 usages — many of them section titles. The value
 * is resolved here because theme variants are pure CSS: `color: 'text.secondary'`
 * syntax only works in `sx`, not in `createTheme`.
 */
export const buildTypography = (
  mode: PaletteMode
): TypographyVariantsOptions => {
  const textSecondary = mode === 'light' ? slate[500] : slate[400]

  return {
    fontFamily,
    h1: { fontSize: fontSize.h1, fontWeight: fontWeight.bold },
    h2: { fontSize: fontSize.h2, fontWeight: fontWeight.bold },
    h3: { fontSize: fontSize.h3, fontWeight: fontWeight.semibold },
    h4: { fontSize: fontSize.h4, fontWeight: fontWeight.semibold },
    h5: { fontSize: fontSize.h5, fontWeight: fontWeight.semibold },
    h6: { fontSize: fontSize.h6, fontWeight: fontWeight.semibold },
    subtitle1: { fontSize: fontSize.subtitle1, color: textSecondary },
    subtitle2: {
      fontSize: fontSize.subtitle2,
      fontWeight: fontWeight.medium,
      color: textSecondary,
    },
    // Centralizes textTransform that previously lived in MuiButton override.
    button: { textTransform: 'none', fontWeight: fontWeight.semibold },
  }
}
