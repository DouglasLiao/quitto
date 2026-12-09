import type { Components, PaletteMode, Theme } from '@mui/material'
import { indigo, radius, shadow, slate, transition } from '../tokens'

/**
 * Overrides de componentes MUI.
 *
 * Os overrides que já existiam (Button, Card, Paper, ListItemButton,
 * TableCell) foram preservados sem mudança de valor — só passaram a usar
 * tokens em vez de hex soltos.
 *
 * Os novos cobrem os componentes mais usados que estavam fora do tema
 * (F-04 em docs/audit/FRONTEND_AUDIT.md): TextField (65 usos), Alert (14),
 * Chip (11), Select (9) e Dialog (7). Sem eles, cada tela repetia ajustes de
 * borda, raio e densidade no `sx` — parte dos 393 `sx` do projeto.
 */
export const buildComponents = (mode: PaletteMode): Components<Theme> => {
  const isLight = mode === 'light'
  const border = isLight ? slate[200] : slate[800]

  return {
    MuiButton: {
      styleOverrides: {
        root: {
          // textTransform/fontWeight agora vêm do variant `button` da
          // tipografia; aqui fica só o que é específico do botão.
          borderRadius: radius.base,
        },
        contained: {
          boxShadow: 'none',
          '&:hover': { boxShadow: 'none' },
        },
      },
    },

    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: radius.card,
          boxShadow: isLight ? shadow.card.light : shadow.card.dark,
          border: `1px solid ${border}`,
          // Evita o overlay de elevação padrão do MUI no modo escuro.
          backgroundImage: 'none',
          transition: transition.card,
          '&:hover': {
            transform: 'translateY(-2px)',
            boxShadow: isLight
              ? shadow.cardHover.light
              : shadow.cardHover.dark,
          },
        },
      },
    },

    MuiPaper: {
      defaultProps: { elevation: 0 },
    },

    MuiListItemButton: {
      styleOverrides: {
        root: {
          borderRadius: radius.base,
          margin: '4px 8px',
          '&.Mui-selected': {
            backgroundColor: isLight ? indigo[50] : 'rgba(99, 102, 241, 0.16)',
            color: isLight ? indigo[600] : indigo[400],
            '& .MuiListItemIcon-root': {
              color: isLight ? indigo[600] : indigo[400],
            },
          },
        },
      },
    },

    MuiTableCell: {
      styleOverrides: {
        root: { borderBottom: `1px solid ${border}` },
      },
    },

    // ── Novos: padronizam o que as telas repetiam no sx ──────────────────

    MuiTextField: {
      defaultProps: {
        // `small` era passado à mão na maioria dos 65 TextField do projeto.
        size: 'small',
        // Rótulo que não colide com o valor ao focar.
        variant: 'outlined',
      },
    },

    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: radius.base,
        },
      },
    },

    MuiSelect: {
      defaultProps: { size: 'small' },
    },

    MuiDialog: {
      styleOverrides: {
        paper: {
          borderRadius: radius.card,
          backgroundImage: 'none',
          border: `1px solid ${border}`,
        },
      },
    },

    MuiDialogTitle: {
      styleOverrides: {
        root: { fontWeight: 600 },
      },
    },

    MuiAlert: {
      styleOverrides: {
        root: { borderRadius: radius.base },
      },
      defaultProps: {
        // Mantém o contraste legível nos dois modos sem depender de alpha.
        variant: 'standard',
      },
    },

    MuiChip: {
      styleOverrides: {
        root: { borderRadius: radius.base, fontWeight: 500 },
      },
    },

    MuiTooltip: {
      defaultProps: { arrow: true },
    },

    // Foco visível e consistente para quem navega por teclado — o app não
    // tinha nenhum estilo de foco próprio (F-07).
    MuiCssBaseline: {
      styleOverrides: {
        ':focus-visible': {
          outline: `2px solid ${isLight ? indigo[600] : indigo[400]}`,
          outlineOffset: 2,
        },
      },
    },
  }
}
