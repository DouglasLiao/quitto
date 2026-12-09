import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'
import { useI18n } from 'src/i18n'

export interface LoadingStateProps {
  /**
   * Text read by screen readers. Describe what is loading (e.g. "Loading
   * payrolls") instead of relying on the generic default.
   */
  label?: string
  /** Minimum area height. Use `false` in small blocks inside cards. */
  minHeight?: number | false
}

/**
 * Loading state for a page or section.
 *
 * **Accessibility:** `CircularProgress` alone announces nothing — it is a
 * `<span>` with `role="progressbar"` and no name. Wrapping it with
 * `role="status"` and `aria-live="polite"` causes screen readers to announce
 * the label when loading appears, and `aria-label` names the progressbar (WCAG 4.1.2).
 */
export function LoadingState({ label, minHeight = 240 }: LoadingStateProps) {
  const { t } = useI18n()
  const resolvedLabel = label ?? t('common.loading')

  return (
    <Box
      role="status"
      aria-live="polite"
      sx={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        py: 6,
        ...(minHeight !== false && { minHeight }),
      }}
    >
      <CircularProgress aria-label={resolvedLabel} />
    </Box>
  )
}
