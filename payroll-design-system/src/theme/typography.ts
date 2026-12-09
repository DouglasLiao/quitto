import type { PaletteMode, TypographyVariantsOptions } from '@mui/material'
import { fontFamily, fontSize, fontWeight, slate } from '../tokens'

/**
 * Variants de tipografia.
 *
 * **O que mudou:** `h1`–`h6` não declaram mais `color`.
 *
 * Antes, cada um dos 8 variants embutia `color: isLight ? '#0F172A' : '#F8FAFC'`
 * (F-04 em docs/audit/FRONTEND_AUDIT.md). Nos títulos isso era ao mesmo tempo
 * redundante e nocivo: redundante porque o valor é exatamente
 * `palette.text.primary`, que já é herdado via CssBaseline; nocivo porque a
 * cor do variant vence a prop, então `<Typography variant="h6" color="error">`
 * pedia vermelho e renderizava cinza-escuro.
 *
 * Removê-los **não altera a aparência** (a cor herdada é a mesma) e devolve o
 * funcionamento da prop `color`.
 *
 * **O que foi preservado de propósito:** `subtitle1`/`subtitle2` continuam com
 * a cor secundária. Ali o tom suave é a intenção de design, não um acidente, e
 * removê-la escureceria 23 usos — vários deles títulos de seção. O valor é
 * resolvido aqui porque variants do tema são CSS puro: a sintaxe
 * `color: 'text.secondary'` só funciona no `sx`, não em `createTheme`.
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
    // Centraliza o textTransform que antes vivia no override do MuiButton.
    button: { textTransform: 'none', fontWeight: fontWeight.semibold },
  }
}
