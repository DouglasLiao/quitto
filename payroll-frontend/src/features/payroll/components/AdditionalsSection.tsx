import React from 'react'
import { Grid, Typography, TextField } from '@mui/material'
import type { Control } from 'react-hook-form'
import type { Provider } from 'src/shared/types'
import { formatCurrency } from 'src/shared/utils/formatters'
import { NumericField } from 'src/features/payroll/components/NumericField'
import type { PayrollFormInputs } from 'src/shared/components/dialogs/PayrollFormDialog'
import { useI18n } from 'src/i18n'

interface CalculationsResult {
  overtimeValue: number
  holidayValue: number
  nightValue: number
  totalOvertime: number
  totalHoliday: number
  totalNight: number
  dsrValue: number
}

interface CalendarInfo {
  workDays: number
  restDays: number
}

interface AdditionalsSectionProps {
  control: Control<PayrollFormInputs>
  selectedProvider: Provider | null
  calculations: CalculationsResult
  calendarInfo: CalendarInfo
}

export const AdditionalsSection: React.FC<AdditionalsSectionProps> = ({
  control,
  selectedProvider,
  calculations,
  calendarInfo,
}) => {
  const { t } = useI18n()
  if (!selectedProvider) {
    return (
      <Typography color="text.secondary" sx={{ p: 2 }}>
        {t('payroll.selectProviderPrompt')}
      </Typography>
    )
  }

  return (
    <Grid container spacing={1.5}>
      {/* Overtime */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ mb: 1, fontWeight: 600 }}>
          {t('payroll.additionals.overtimeTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 4 }}>
        <NumericField
          name="overtime_hours_50"
          label={t('payroll.additionals.overtime')}
          control={control}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.overtimeRate')}
          value={formatCurrency(calculations.overtimeValue)}
          fullWidth
          disabled
          sx={{ bgcolor: 'action.hover' }}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.overtimeTotal')}
          value={formatCurrency(calculations.totalOvertime)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'success.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'success.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>

      {/* Holidays */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ mt: 1, mb: 1, fontWeight: 600 }}>
          {t('payroll.additionals.holidaysTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 4 }}>
        <NumericField
          name="holiday_hours"
          label={t('payroll.additionals.holidayHours')}
          control={control}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.holidayRate')}
          value={formatCurrency(calculations.holidayValue)}
          fullWidth
          disabled
          sx={{ bgcolor: 'action.hover' }}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.holidayTotal')}
          value={formatCurrency(calculations.totalHoliday)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'success.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'success.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>

      {/* DSR */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ mt: 1, mb: 1, fontWeight: 600 }}>
          {t('payroll.additionals.dsrTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.dsrFormula')}
          value={`(HE+Fer)/${calendarInfo.workDays}×${calendarInfo.restDays}`}
          fullWidth
          disabled
          sx={{ bgcolor: 'action.hover' }}
        />
      </Grid>
      <Grid size={{ xs: 8 }}>
        <TextField
          label={t('payroll.additionals.dsrValue')}
          value={formatCurrency(calculations.dsrValue)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'success.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'success.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>

      {/* Night Hours */}
      <Grid size={{ xs: 12 }}>
        <Typography variant="subtitle2" sx={{ mt: 1, mb: 1, fontWeight: 600 }}>
          {t('payroll.additionals.nightTitle')}
        </Typography>
      </Grid>
      <Grid size={{ xs: 4 }}>
        <NumericField
          name="night_hours"
          label={t('payroll.additionals.nightHours')}
          control={control}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.nightRate')}
          value={formatCurrency(calculations.nightValue)}
          fullWidth
          disabled
          sx={{ bgcolor: 'action.hover' }}
        />
      </Grid>
      <Grid size={{ xs: 4 }}>
        <TextField
          label={t('payroll.additionals.nightTotal')}
          value={formatCurrency(calculations.totalNight)}
          fullWidth
          disabled
          sx={{
            bgcolor: 'success.100',
            '& .MuiInputBase-input.Mui-disabled': {
              color: 'success.dark',
              fontWeight: 600,
            },
          }}
        />
      </Grid>
    </Grid>
  )
}
