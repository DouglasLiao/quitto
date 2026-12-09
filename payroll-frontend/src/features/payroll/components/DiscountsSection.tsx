import React from 'react'
import { Grid, Typography, TextField } from '@mui/material'
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider'
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs'
import { TimeField } from '@mui/x-date-pickers/TimeField'
import dayjs, { type Dayjs } from 'dayjs'
import type { Control } from 'react-hook-form'
import { Controller, useWatch } from 'react-hook-form'
import type { Provider } from 'src/shared/types'
import { formatCurrency } from 'src/shared/utils/formatters'
import { NumericField } from 'src/features/payroll/components/NumericField'
import type { PayrollFormInputs } from 'src/shared/components/dialogs/PayrollFormDialog'
import { useI18n } from 'src/i18n'

interface CalculationsResult {
  lateDiscount: number
  absenceDiscount: number
  workDaysForVT: number
  calculatedVT: number
  totalDiscounts: number
}

interface DiscountsSectionProps {
  control: Control<PayrollFormInputs>
  selectedProvider: Provider | null
  calculations: CalculationsResult
}

export const DiscountsSection: React.FC<DiscountsSectionProps> = ({
  control,
  selectedProvider,
  calculations,
}) => {
  const { t } = useI18n()
  // Read-only mirror of the real absence_days input (display only, no second Controller)
  const absenceDays = useWatch({ control, name: 'absence_days' })

  if (!selectedProvider) {
    return (
      <Typography color="text.secondary" sx={{ p: 2 }}>
        {t('payroll.selectProviderPrompt')}
      </Typography>
    )
  }

  return (
    <Grid container spacing={1.5}>
      {/* Lateness */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
          {t('payroll.discounts.lateTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 6 }}>
        <LocalizationProvider dateAdapter={AdapterDayjs} adapterLocale="pt-br">
          <Controller
            name="late_minutes"
            control={control}
            render={({ field }) => (
              <TimeField
                label={t('payroll.discounts.lateTime')}
                format="HH:mm"
                value={(() => {
                  // Convert minutes to dayjs time object for display
                  const totalMinutes = field.value || 0
                  const hours = Math.floor(totalMinutes / 60)
                  const minutes = totalMinutes % 60
                  return dayjs().hour(hours).minute(minutes).second(0)
                })()}
                onChange={(newValue: Dayjs | null) => {
                  // Convert HH:mm back to total minutes
                  const totalMinutes = newValue
                    ? newValue.hour() * 60 + newValue.minute()
                    : 0
                  field.onChange(totalMinutes)
                }}
                slotProps={{
                  textField: {
                    fullWidth: true,
                    helperText: t('payroll.discounts.lateHelper'),
                  },
                }}
              />
            )}
          />
        </LocalizationProvider>
      </Grid>
      <Grid size={{ xs: 6 }}>
        <TextField
          label={t('payroll.discounts.discountValue')}
          value={formatCurrency(calculations.lateDiscount)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'error.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'error.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>

      {/* Absences */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
          {t('payroll.discounts.absencesTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 6 }}>
        <NumericField
          name="absence_days"
          label={t('payroll.discounts.absenceDays')}
          control={control}
          helperText={t('payroll.discounts.absenceHelper')}
        />
      </Grid>
      <Grid size={{ xs: 6 }}>
        <TextField
          label={t('payroll.discounts.absenceDiscount')}
          value={formatCurrency(calculations.absenceDiscount)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'error.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'error.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>

      {/* Transport Voucher (when enabled) */}
      {selectedProvider.vt_enabled && (
        <>
          <Grid size={{ xs: 12 }}>
            <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
              {t('payroll.discounts.vtSeparateTitle')}
            </Typography>
          </Grid>
          <Grid size={{ xs: 4 }}>
            <TextField
              label={t('payroll.discounts.absenceDays')}
              value={absenceDays ?? 0}
              fullWidth
              disabled
              helperText={t('payroll.discounts.vtAutoDeducted')}
            />
          </Grid>
          <Grid size={{ xs: 4 }}>
            <TextField
              label={t('payroll.discounts.vtUnitDay')}
              value={`R$ ${(selectedProvider.vt_trips_per_day * parseFloat(selectedProvider.vt_fare)).toFixed(2)}`}
              fullWidth
              disabled
              helperText={t('payroll.discounts.vtUnitHelper', {
                trips: selectedProvider.vt_trips_per_day,
                fare: selectedProvider.vt_fare,
              })}
              sx={{
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'info.main',
                  fontWeight: 600,
                },
              }}
            />
          </Grid>
          <Grid size={{ xs: 4 }}>
            <TextField
              label={t('payroll.discounts.vtEstimatedTotal')}
              value={formatCurrency(calculations.calculatedVT)}
              fullWidth
              disabled
              helperText={t('payroll.discounts.vtEstimatedHelper', {
                days: Math.max(0, calculations.workDaysForVT),
              })}
              sx={{
                bgcolor: 'info.50',
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'info.dark',
                  fontWeight: 600,
                },
              }}
            />
          </Grid>
        </>
      )}

      {/* Manual Discounts */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
          {t('payroll.discounts.manualTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 8 }}>
        <NumericField
          name="manual_discounts"
          label={t('payroll.discounts.manualLabel')}
          control={control}
          placeholder="0,00"
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.discounts.totalDiscounts')}
          value={formatCurrency(calculations.totalDiscounts)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'error.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'error.dark',
              fontWeight: 700,
              fontSize: '1.1rem',
            },
          }}
        />
      </Grid>
    </Grid>
  )
}
