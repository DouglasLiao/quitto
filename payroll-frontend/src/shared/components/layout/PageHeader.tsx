import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import type { ReactNode } from 'react'
import { useI18n } from 'src/i18n'

export interface PageHeaderProps {
  title: string
  /** Supporting line below the title. */
  subtitle?: string
  /** Actions aligned to the right of the title: buttons, selectors, filters. */
  actions?: ReactNode
  /** On detail pages, displays a back button above the title. */
  onBack?: () => void
  backLabel?: string
}

/**
 * Standard page header: title, optional subtitle, and actions area.
 * Uses `component="h1"` with `variant="h4"` to keep semantic heading hierarchy.
 */
export function PageHeader({
  title,
  subtitle,
  actions,
  onBack,
  backLabel,
}: PageHeaderProps) {
  const { t } = useI18n()
  const resolvedBackLabel = backLabel ?? t('common.back')

  return (
    <Box sx={{ mb: 3 }}>
      {onBack && (
        <Button
          startIcon={<ArrowBackIcon />}
          onClick={onBack}
          sx={{ mb: 1, ml: -1 }}
        >
          {resolvedBackLabel}
        </Button>
      )}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 2,
        }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {title}
          </Typography>
          {subtitle && (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {subtitle}
            </Typography>
          )}
        </Box>
        {actions && (
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: 1,
            }}
          >
            {actions}
          </Box>
        )}
      </Box>
    </Box>
  )
}
