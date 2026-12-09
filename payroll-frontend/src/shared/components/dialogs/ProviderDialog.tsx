import {
  Box,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  Grid,
  TextField,
  Typography,
} from '@mui/material'
import { CheckCircle, Error as ErrorIcon } from '@mui/icons-material'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useEffect, useMemo } from 'react'
import { CustomMenuItem } from 'src/shared/components/menu/CustomMenuItem'
import { CPFInput } from 'src/shared/components/inputs/InputMasks'
import {
  validateCPF,
  validateCNPJ,
  onlyLetters,
  validateEmail,
  isPositiveNumber,
} from 'src/shared/utils/validators'
import type { Provider } from 'src/shared/types'
import { useI18n } from 'src/i18n'

// ── Schema ────────────────────────────────────────────────────────────────────

const createProviderSchema = (t: (key: string) => string) =>
  z
    .object({
      name: z
        .string()
        .min(3, t('providers.dialog.validation.nameMin'))
        .max(100, t('providers.dialog.validation.nameMax'))
        .refine(onlyLetters, t('providers.dialog.validation.nameLetters')),

      document: z
        .string()
        .min(1, t('providers.dialog.validation.documentRequired'))
        .refine((val) => {
          const cleaned = val.replace(/\D/g, '')
          return cleaned.length === 11 || cleaned.length === 14
        }, t('providers.dialog.validation.documentLength'))
        .refine((val) => {
          const cleaned = val.replace(/\D/g, '')
          if (cleaned.length === 11) return validateCPF(val)
          if (cleaned.length === 14) return validateCNPJ(val)
          return false
        }, t('providers.dialog.validation.documentInvalid')),

      role: z
        .string()
        .min(2, t('providers.dialog.validation.roleRequired'))
        .max(50, t('providers.dialog.validation.roleMax')),

      monthly_value: z
        .string()
        .min(1, t('providers.dialog.validation.monthlyValueRequired'))
        .refine(
          (val) => isPositiveNumber(val),
          t('providers.dialog.validation.monthlyValuePositive')
        ),

      payment_method: z.enum(['PIX', 'TED', 'TRANSFER'], {
        message: t('providers.dialog.validation.paymentMethodInvalid'),
      }),

      pix_key: z.string().optional(),
      bank_name: z.string().optional(),
      bank_agency: z.string().optional(),
      bank_account: z.string().optional(),

      email: z
        .string()
        .optional()
        .refine(
          (val) => !val || validateEmail(val),
          t('providers.dialog.validation.emailInvalid')
        )
        .or(z.literal('')),

      description: z
        .string()
        .max(500, t('providers.dialog.validation.descriptionMax'))
        .optional(),

      vt_enabled: z.boolean().optional(),
      vt_fare: z.string().optional(),
      vt_trips_per_day: z.number().min(0).optional(),
    })
    .refine(
      (data) => {
        if (data.payment_method === 'PIX' && !data.pix_key) return false
        return true
      },
      {
        message: t('providers.dialog.validation.pixKeyRequired'),
        path: ['pix_key'],
      }
    )
    .refine(
      (data) => {
        if (
          data.payment_method !== 'PIX' &&
          (!data.bank_name || !data.bank_account)
        )
          return false
        return true
      },
      {
        message: t('providers.dialog.validation.bankDetailsRequired'),
        path: ['bank_name'],
      }
    )

export type ProviderFormInputs = z.infer<
  ReturnType<typeof createProviderSchema>
>

const DEFAULT_PROVIDER_VALUES: ProviderFormInputs = {
  name: '',
  document: '',
  role: '',
  monthly_value: '',
  payment_method: 'PIX',
  pix_key: '',
  bank_name: '',
  bank_agency: '',
  bank_account: '',
  email: '',
  description: '',
  vt_enabled: false,
  vt_fare: '4.60',
  vt_trips_per_day: 4,
}

// ── Props ─────────────────────────────────────────────────────────────────────

interface ProviderDialogProps {
  open: boolean
  provider?: Provider | null
  onClose: () => void
  onSubmit: (data: ProviderFormInputs) => void
  isSubmitting?: boolean
}

// ── Component ─────────────────────────────────────────────────────────────────

export const ProviderDialog = ({
  open,
  provider,
  onClose,
  onSubmit,
  isSubmitting = false,
}: ProviderDialogProps) => {
  const { t } = useI18n()
  const providerSchema = useMemo(() => createProviderSchema(t), [t])

  const {
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProviderFormInputs>({
    resolver: zodResolver(providerSchema),
    defaultValues: DEFAULT_PROVIDER_VALUES,
  })

  // useWatch instead of watch(): react-hook-form's `watch` returns a function
  // that React Compiler cannot memoize, so it skipped memoizing THIS entire
  // 443-line component — it was the only remaining lint warning in the project.
  // useWatch subscribes to the field via `control` and is memoization-safe.
  const paymentMethod = useWatch({ control, name: 'payment_method' })
  const vtEnabled = useWatch({ control, name: 'vt_enabled' })

  // Populate form when editing
  useEffect(() => {
    if (provider) {
      reset({
        name: provider.name,
        document: provider.document ?? '',
        role: provider.role,
        monthly_value: provider.monthly_value,
        payment_method: provider.payment_method,
        pix_key: provider.pix_key || '',
        bank_name: provider.bank_name || '',
        bank_agency: provider.bank_agency || '',
        bank_account: provider.bank_account || '',
        email: provider.email || '',
        description: provider.description || '',
        vt_enabled: provider.vt_enabled || false,
        vt_fare: provider.vt_fare || '4.60',
        vt_trips_per_day: provider.vt_trips_per_day || 4,
      })
    } else {
      reset(DEFAULT_PROVIDER_VALUES)
    }
  }, [provider, reset, open])

  const handleClose = () => {
    reset(DEFAULT_PROVIDER_VALUES)
    onClose()
  }

  return (
    <Dialog open={open} onClose={handleClose} maxWidth="sm" fullWidth>
      <DialogTitle>
        {provider
          ? t('providers.dialog.editTitle')
          : t('providers.dialog.newTitle')}
      </DialogTitle>

      <form onSubmit={handleSubmit(onSubmit)}>
        <DialogContent>
          <Grid container spacing={2}>
            {/* Name */}
            <Grid size={{ xs: 12 }}>
              <Controller
                name="name"
                control={control}
                render={({ field }) => (
                  <TextField
                    {...field}
                    label={t('providers.dialog.nameLabel')}
                    fullWidth
                    error={!!errors.name}
                    helperText={errors.name?.message}
                  />
                )}
              />
            </Grid>

            {/* CPF/CNPJ */}
            <Grid size={{ xs: 12 }}>
              <Controller
                name="document"
                control={control}
                render={({ field, fieldState }) => (
                  <CPFInput
                    {...field}
                    label={t('providers.dialog.documentLabel')}
                    fullWidth
                    required
                    disabled={!!provider?.document}
                    error={!!fieldState.error}
                    helperText={
                      provider?.document
                        ? t('providers.dialog.documentImmutable')
                        : fieldState.error?.message
                    }
                    slotProps={{
                      input: {
                        endAdornment: fieldState.error ? (
                          <ErrorIcon color="error" fontSize="small" />
                        ) : field.value && !fieldState.error ? (
                          <CheckCircle color="success" fontSize="small" />
                        ) : null,
                      },
                    }}
                  />
                )}
              />
            </Grid>

            {/* Role + Monthly Value */}
            <Grid size={{ xs: 6 }}>
              <Controller
                name="role"
                control={control}
                render={({ field }) => (
                  <TextField
                    {...field}
                    label={t('providers.dialog.roleLabel')}
                    fullWidth
                    error={!!errors.role}
                    helperText={errors.role?.message}
                  />
                )}
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <Controller
                name="monthly_value"
                control={control}
                render={({ field }) => (
                  <TextField
                    {...field}
                    label={t('providers.dialog.monthlyValueLabel')}
                    fullWidth
                    error={!!errors.monthly_value}
                    helperText={errors.monthly_value?.message}
                  />
                )}
              />
            </Grid>

            {/* Payment Method */}
            <Grid size={{ xs: 12 }}>
              <Controller
                name="payment_method"
                control={control}
                render={({ field }) => (
                  <TextField
                    {...field}
                    select
                    label={t('providers.dialog.paymentMethodLabel')}
                    fullWidth
                  >
                    <CustomMenuItem value="PIX">PIX</CustomMenuItem>
                    <CustomMenuItem value="TED">TED</CustomMenuItem>
                    <CustomMenuItem value="TRANSFER">
                      {t('providers.dialog.paymentTransfer')}
                    </CustomMenuItem>
                  </TextField>
                )}
              />
            </Grid>

            {/* PIX or Bank Details */}
            {paymentMethod === 'PIX' ? (
              <Grid size={{ xs: 12 }}>
                <Controller
                  name="pix_key"
                  control={control}
                  render={({ field }) => (
                    <TextField
                      {...field}
                      label={t('providers.dialog.pixKeyLabel')}
                      fullWidth
                      error={!!errors.pix_key}
                      helperText={errors.pix_key?.message}
                    />
                  )}
                />
              </Grid>
            ) : (
              <>
                <Grid size={{ xs: 12 }}>
                  <Controller
                    name="bank_name"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        label={t('providers.dialog.bankNameLabel')}
                        fullWidth
                        error={!!errors.bank_name}
                        helperText={errors.bank_name?.message}
                      />
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 6 }}>
                  <Controller
                    name="bank_agency"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        label={t('providers.dialog.bankAgencyLabel')}
                        fullWidth
                      />
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 6 }}>
                  <Controller
                    name="bank_account"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        label={t('providers.dialog.bankAccountLabel')}
                        fullWidth
                        error={!!errors.bank_account}
                        helperText={errors.bank_account?.message}
                      />
                    )}
                  />
                </Grid>
              </>
            )}

            {/* Email */}
            <Grid size={{ xs: 12 }}>
              <Controller
                name="email"
                control={control}
                render={({ field }) => (
                  <TextField
                    {...field}
                    label={t('providers.dialog.emailLabel')}
                    fullWidth
                    error={!!errors.email}
                    helperText={errors.email?.message}
                  />
                )}
              />
            </Grid>

            {/* Transport Voucher */}
            <Grid size={{ xs: 12 }}>
              <Controller
                name="vt_enabled"
                control={control}
                render={({ field }) => (
                  <Box sx={{ display: 'flex', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={field.value}
                      onChange={(e) => {
                        field.onChange(e.target.checked)
                      }}
                    />
                    <Typography sx={{ ml: 1 }}>
                      {t('providers.dialog.vtEnabledLabel')}
                    </Typography>
                  </Box>
                )}
              />
            </Grid>

            {vtEnabled && (
              <>
                <Grid size={{ xs: 6 }}>
                  <Controller
                    name="vt_fare"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        label={t('providers.dialog.vtFareLabel')}
                        fullWidth
                        placeholder="4.60"
                      />
                    )}
                  />
                </Grid>
                <Grid size={{ xs: 6 }}>
                  <Controller
                    name="vt_trips_per_day"
                    control={control}
                    render={({ field }) => (
                      <TextField
                        {...field}
                        label={t('providers.dialog.vtTripsLabel')}
                        type="number"
                        fullWidth
                        value={field.value || ''}
                        onChange={(e) =>
                          field.onChange(parseInt(e.target.value) || 0)
                        }
                      />
                    )}
                  />
                </Grid>
              </>
            )}
          </Grid>
        </DialogContent>

        <Box sx={{ p: 2, display: 'flex', justifyContent: 'flex-end', gap: 1 }}>
          <Button onClick={handleClose}>{t('common.cancel')}</Button>
          <Button type="submit" variant="contained" disabled={isSubmitting}>
            {provider ? t('common.save') : t('providers.dialog.create')}
          </Button>
        </Box>
      </form>
    </Dialog>
  )
}
