import React from 'react'
import { Grid, Typography, TextField, Autocomplete, Alert } from '@mui/material'
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider'
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs'
import { DatePicker } from '@mui/x-date-pickers/DatePicker'
import type { Dayjs } from 'dayjs'
import { Controller, type Control, type FieldErrors } from 'react-hook-form'
import type { Provider } from 'src/shared/types'
import { formatCurrency } from 'src/shared/utils/formatters'
import type { PayrollFormInputs } from 'src/shared/components/dialogs/PayrollFormDialog'
import { useI18n } from 'src/i18n'

interface ProportionalInfo {
  workedDays: number
  totalDays: number
  proportionalValue: number
}

interface ContractDataSectionProps {
  control: Control<PayrollFormInputs>
  errors: FieldErrors<PayrollFormInputs>
  providers: Provider[]
  selectedProvider: Provider | null
  selectedMonth: Dayjs | null
  selectedDate: Dayjs | null
  proportionalInfo: ProportionalInfo | null
  hourlyRate: number
  onProviderChange: (providerId: number) => void
  onMonthChange: (month: Dayjs | null) => void
  onDateChange: (date: Dayjs | null) => void
  isEditMode?: boolean
}

export const ContractDataSection: React.FC<ContractDataSectionProps> = ({
  control,
  errors,
  providers,
  selectedProvider,
  selectedMonth,
  selectedDate,
  proportionalInfo,
  hourlyRate,
  onProviderChange,
  onMonthChange,
  onDateChange,
  isEditMode = false,
}) => {
  const { t } = useI18n()
  return (
    <Grid container spacing={1.5}>
      <Grid size={{ xs: 12 }}>
        <Controller
          name="provider_id"
          control={control}
          render={({ field }) => (
            <Autocomplete
              options={providers || []}
              getOptionLabel={(option) => `${option.name} - ${option.role}`}
              value={
                providers?.find((p) => p.id === field.value) ||
                null ||
                undefined
              }
              onChange={(_event, newValue) => {
                onProviderChange(newValue?.id || 0)
                field.onChange(newValue?.id || 0)
              }}
              disableClearable
              disabled={isEditMode}
              renderInput={(params) => (
                <TextField
                  {...params}
                  label={t('payroll.provider')}
                  error={!!errors.provider_id}
                  helperText={
                    errors.provider_id?.message ||
                    t('payroll.contract.selectProviderHelper')
                  }
                  required
                />
              )}
              noOptionsText={t('payroll.contract.noProviders')}
              loadingText={t('common.loading')}
            />
          )}
        />
      </Grid>

      <Grid size={{ xs: 6 }}>
        <LocalizationProvider dateAdapter={AdapterDayjs} adapterLocale="pt-br">
          <Controller
            name="reference_month"
            control={control}
            render={({ field }) => (
              <DatePicker
                label={t('payroll.contract.referenceMonth')}
                views={['month', 'year']}
                format="MM/YYYY"
                value={selectedMonth}
                onChange={(newValue) => {
                  onMonthChange(newValue)
                  field.onChange(newValue ? newValue.format('MM/YYYY') : '')
                }}
                disabled={isEditMode}
                slotProps={{
                  textField: {
                    fullWidth: true,
                    error: !!errors.reference_month,
                    helperText:
                      errors.reference_month?.message ||
                      t('payroll.contract.referenceMonthHelper'),
                    required: true,
                  },
                }}
              />
            )}
          />
        </LocalizationProvider>
      </Grid>

      <Grid size={{ xs: 6 }}>
        <LocalizationProvider dateAdapter={AdapterDayjs} adapterLocale="pt-br">
          <Controller
            name="hired_date"
            control={control}
            render={({ field }) => (
              <DatePicker
                label={t('payroll.contract.hiredDate')}
                format="DD/MM/YYYY"
                value={selectedDate}
                onChange={(newValue) => {
                  onDateChange(newValue)
                  field.onChange(
                    newValue ? newValue.format('YYYY-MM-DD') : null
                  )
                }}
                slotProps={{
                  textField: {
                    fullWidth: true,
                    helperText: t('payroll.contract.hiredDateHelper'),
                  },
                }}
              />
            )}
          />
        </LocalizationProvider>
      </Grid>

      {proportionalInfo && (
        <Grid size={{ xs: 12 }}>
          <Alert severity="info" sx={{ mt: 1 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              {t('payroll.contract.proportionalTitle')}
            </Typography>
            <Typography variant="body2">
              {t('payroll.contract.workedDays', {
                worked: proportionalInfo.workedDays,
                total: proportionalInfo.totalDays,
              })}
            </Typography>
            <Typography variant="body2">
              {t('payroll.contract.proportionalValue', {
                value: formatCurrency(proportionalInfo.proportionalValue),
              })}
            </Typography>
          </Alert>
        </Grid>
      )}

      {selectedProvider && (
        <>
          <Grid size={{ xs: 3 }}>
            <TextField
              label={t('payroll.contract.monthlyValue')}
              value={formatCurrency(selectedProvider.monthly_value)}
              fullWidth
              disabled
              sx={{
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'text.primary',
                },
              }}
            />
          </Grid>
          <Grid size={{ xs: 3 }}>
            <TextField
              label={t('payroll.contract.monthlyHours')}
              value={`${selectedProvider.monthly_hours}h`}
              fullWidth
              disabled
              sx={{
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'text.primary',
                },
              }}
            />
          </Grid>
          <Grid size={{ xs: 3 }}>
            <TextField
              label={t('payroll.contract.advancePct')}
              value={`${selectedProvider.advance_percentage}%`}
              fullWidth
              disabled
              sx={{
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'text.primary',
                },
              }}
            />
          </Grid>
          <Grid size={{ xs: 3 }}>
            <TextField
              label="Valor da Hora"
              value={formatCurrency(hourlyRate)}
              fullWidth
              disabled
              sx={{
                '& .MuiInputBase-input.Mui-disabled': {
                  color: 'primary.main',
                  fontWeight: 600,
                },
                bgcolor: 'action.hover',
              }}
            />
          </Grid>
        </>
      )}
    </Grid>
  )
}
