import type { Components, PaletteMode, Theme } from '@mui/material'
import { indigo, radius, shadow, slate, transition } from '../tokens'

/**
 * MUI component overrides.
 *
 * Pre-existing overrides (Button, Card, Paper, ListItemButton, TableCell) were
 * preserved without value changes — only switched to tokens instead of raw hex.
 *
 * New overrides cover the most-used components that were outside the theme
 * (finding F-04 of the 2026-12 frontend audit): TextField (65 usages), Alert (14),
 * Chip (11), Select (9), and Dialog (7). Without them, each screen repeated
 * border, radius, and density tweaks in `sx` — part of the project's 393 `sx`.
 */
export const buildComponents = (mode: PaletteMode): Components<Theme> => {
  const isLight = mode === 'light'
  const border = isLight ? slate[200] : slate[800]

  return {
    MuiButton: {
      styleOverrides: {
        root: {
          // textTransform/fontWeight now come from the typography `button`
          // variant; only button-specific styles stay here.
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
          // Avoids MUI's default elevation overlay in dark mode.
          backgroundImage: 'none',
          transition: transition.card,
          '&:hover': {
            transform: 'translateY(-2px)',
            boxShadow: isLight ? shadow.cardHover.light : shadow.cardHover.dark,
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

    // ── New: standardize what screens repeated in sx ─────────────────────

    MuiTextField: {
      defaultProps: {
        // `small` was manually passed to most of the 65 TextFields in the project.
        size: 'small',
        // Label that does not collide with the value on focus.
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
        // Keeps contrast readable in both modes without relying on alpha.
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

    // Visible, consistent focus ring for keyboard users — the app previously
    // had no custom focus style (F-07).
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
