import React from 'react'
import { Grid, Typography, Box, Divider } from '@mui/material'
import type { Provider } from 'src/shared/types'
import { formatCurrency } from 'src/shared/utils/formatters'
import { useI18n } from 'src/i18n'

interface CalculationsResult {
  totalAdditionals: number
  totalDiscounts: number
  advanceValue: number
  finalValue: number
  calculatedVT: number
}

interface PaymentSummarySectionProps {
  selectedProvider: Provider | null
  calculations: CalculationsResult
}

export const PaymentSummarySection: React.FC<PaymentSummarySectionProps> = ({
  selectedProvider,
  calculations,
}) => {
  const { t } = useI18n()
  if (!selectedProvider) {
    return (
      <Typography color="text.secondary" sx={{ p: 2 }}>
        {t('payroll.summary.selectProvider')}
      </Typography>
    )
  }

  return (
    <Grid container spacing={1.5}>
      <Grid size={{ xs: 3 }}>
        <Typography variant="caption" sx={{ opacity: 0.8, color: 'inherit' }}>
          {t('payroll.summary.contractValue')}
        </Typography>
        <Typography variant="h6" sx={{ color: 'inherit' }}>
          {formatCurrency(selectedProvider.monthly_value)}
        </Typography>
      </Grid>
      <Grid size={{ xs: 3 }}>
        <Typography variant="caption" sx={{ opacity: 0.8, color: 'inherit' }}>
          {t('payroll.summary.advance')}
        </Typography>
        <Typography variant="h6" sx={{ color: 'inherit' }}>
          - {formatCurrency(calculations.advanceValue)}
        </Typography>
      </Grid>
      <Grid size={{ xs: 3 }}>
        <Typography variant="caption" sx={{ opacity: 0.8, color: 'inherit' }}>
          {t('payroll.summary.totalAdditionals')}
        </Typography>
        <Typography variant="h6" sx={{ color: 'success.light' }}>
          + {formatCurrency(calculations.totalAdditionals)}
        </Typography>
      </Grid>
      <Grid size={{ xs: 3 }}>
        <Typography variant="caption" sx={{ opacity: 0.8, color: 'inherit' }}>
          {t('payroll.summary.totalDiscounts')}
        </Typography>
        <Typography variant="h6" sx={{ color: 'error.light' }}>
          - {formatCurrency(calculations.totalDiscounts)}
        </Typography>
      </Grid>
      <Grid size={{ xs: 12 }}>
        <Divider sx={{ my: 1, borderColor: 'primary.light' }} />
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <Typography
            variant="h5"
            sx={{
              fontWeight: 700,
              color: 'inherit',
            }}
          >
            {t('payroll.summary.finalAmount')}
          </Typography>
          <Typography
            variant="h3"
            sx={{
              fontWeight: 700,
              color: 'inherit',
            }}
          >
            {formatCurrency(calculations.finalValue)}
          </Typography>
        </Box>
      </Grid>

      {/* Separate VT Payment Section */}
      {selectedProvider?.vt_enabled && calculations.calculatedVT > 0 && (
        <>
          <Grid size={{ xs: 12 }}>
            <Divider sx={{ my: 2, borderColor: 'primary.light' }} />
          </Grid>
          <Grid size={{ xs: 12 }}>
            <Box
              sx={{
                p: 2,
                bgcolor: 'info.main',
                borderRadius: 2,
                color: 'info.contrastText',
              }}
            >
              <Typography variant="h6" sx={{ mb: 1, fontWeight: 600 }}>
                {t('payroll.discounts.vtSeparateTitle')}
              </Typography>
              <Box
                sx={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <Typography variant="body2">
                  {t('payroll.summary.separateVtAmount')}
                </Typography>
                <Typography variant="h5" sx={{ fontWeight: 700 }}>
                  {formatCurrency(calculations.calculatedVT)}
                </Typography>
              </Box>
            </Box>
          </Grid>
        </>
      )}
    </Grid>
  )
}
