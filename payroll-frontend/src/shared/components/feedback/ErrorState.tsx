import Alert from '@mui/material/Alert'
import AlertTitle from '@mui/material/AlertTitle'
import Button from '@mui/material/Button'
import { useI18n } from 'src/i18n'

export interface ErrorStateProps {
  /** Already-processed message — use `extractApiError` at the source. */
  message: string
  title?: string
  /** When provided, renders retry button (typically `refetch`). */
  onRetry?: () => void
}

/**
 * Error state for a page or section.
 */
export function ErrorState({ message, title, onRetry }: ErrorStateProps) {
  const { t } = useI18n()
  const resolvedTitle = title ?? t('common.errorLoadTitle')

  return (
    <Alert
      severity="error"
      action={
        onRetry && (
          <Button color="inherit" size="small" onClick={onRetry}>
            {t('common.retry')}
          </Button>
        )
      }
    >
      <AlertTitle>{resolvedTitle}</AlertTitle>
      {message}
    </Alert>
  )
}
