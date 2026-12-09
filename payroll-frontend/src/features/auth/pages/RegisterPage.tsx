import { useState } from 'react'
import {
  Box,
  TextField,
  Typography,
  Alert,
  Link as MuiLink,
  CircularProgress,
} from '@mui/material'
import { Link } from 'react-router-dom'
import { authApi } from 'src/features/auth/api/authApi'
import { useMutation } from '@tanstack/react-query'
import { useAuth } from 'src/features/auth/context/AuthContext'
import { extractApiError, getFieldErrors } from 'src/shared/api/apiError'
import { useI18n } from 'src/i18n'
import AuthCard from 'src/shared/components/auth/AuthCard'
import GradientButton from 'src/shared/components/auth/GradientButton'

const RegisterPage = () => {
  const { logout } = useAuth()
  const { t } = useI18n()
  const [formData, setFormData] = useState({
    email: '',
    username: '',
    password: '',
    password_confirm: '',
    first_name: '',
    last_name: '',
    company_name: '',
    company_cnpj: '',
    company_phone: '',
  })
  const registerMutation = useMutation({
    mutationFn: (data: typeof formData) => authApi.register(data),
    onSuccess: () => {
      // Success state handled in render
      setFormData({
        email: '',
        username: '',
        password: '',
        password_confirm: '',
        first_name: '',
        last_name: '',
        company_name: '',
        company_cnpj: '',
        company_phone: '',
      })
    },
  })

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target
    setFormData((prev) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (formData.password !== formData.password_confirm) {
      alert(t('error.auth_passwords_mismatch'))
      return
    }
    registerMutation.mutate(formData)
  }

  const emailError = registerMutation.isError
    ? getFieldErrors(registerMutation.error).email?.[0]
    : undefined

  return (
    <AuthCard>
      {!registerMutation.isSuccess && (
        <>
          <Typography
            component="h1"
            variant="h4"
            sx={{ mb: 1, fontWeight: 700, textAlign: 'center' }}
          >
            {t('auth.register.title')}
          </Typography>
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ mb: 3, textAlign: 'center' }}
          >
            {t('auth.register.subtitle')}
          </Typography>

          {registerMutation.isError && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {extractApiError(registerMutation.error)}
            </Alert>
          )}

          <Box component="form" onSubmit={handleSubmit} sx={{ width: '100%' }}>
            <TextField
              fullWidth
              label={t('auth.register.email')}
              name="email"
              type="email"
              value={formData.email}
              onChange={handleChange}
              required
              sx={{ mb: 2 }}
              error={!!emailError}
              helperText={emailError ?? ''}
            />

            <Typography
              variant="subtitle2"
              sx={{ mb: 1, mt: 2, fontWeight: 'bold' }}
            >
              {t('auth.register.companyDetails')}
            </Typography>

            <TextField
              fullWidth
              label={t('auth.register.companyName')}
              name="company_name"
              value={formData.company_name}
              onChange={handleChange}
              required
              sx={{ mb: 2 }}
            />

            <Box sx={{ display: 'flex', gap: 2, mb: 2 }}>
              <TextField
                fullWidth
                label={t('auth.register.cnpj')}
                name="company_cnpj"
                value={formData.company_cnpj}
                onChange={handleChange}
                required
              />
              <TextField
                fullWidth
                label={t('auth.register.phone')}
                name="company_phone"
                value={formData.company_phone}
                onChange={handleChange}
              />
            </Box>

            <Typography
              variant="subtitle2"
              sx={{ mb: 1, mt: 2, fontWeight: 'bold' }}
            >
              {t('auth.register.masterUser')}
            </Typography>

            <TextField
              fullWidth
              label={t('auth.register.username')}
              name="username"
              value={formData.username}
              onChange={handleChange}
              required
              sx={{ mb: 2 }}
            />

            <Box sx={{ display: 'flex', gap: 2, mb: 2 }}>
              <TextField
                fullWidth
                label={t('auth.register.firstName')}
                name="first_name"
                value={formData.first_name}
                onChange={handleChange}
              />
              <TextField
                fullWidth
                label={t('auth.register.lastName')}
                name="last_name"
                value={formData.last_name}
                onChange={handleChange}
              />
            </Box>

            <TextField
              fullWidth
              label={t('auth.register.password')}
              name="password"
              type="password"
              value={formData.password}
              onChange={handleChange}
              required
              sx={{ mb: 2 }}
              helperText={t('auth.register.passwordHelper')}
            />

            <TextField
              fullWidth
              label={t('auth.register.confirmPassword')}
              name="password_confirm"
              type="password"
              value={formData.password_confirm}
              onChange={handleChange}
              required
              sx={{ mb: 3 }}
            />

            <GradientButton
              fullWidth
              type="submit"
              variant="contained"
              size="large"
              disabled={registerMutation.isPending}
              sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
            >
              {registerMutation.isPending ? (
                <CircularProgress size={24} color="inherit" />
              ) : (
                t('auth.register.title')
              )}
            </GradientButton>

            <Box sx={{ textAlign: 'center', mt: 2 }}>
              <Typography variant="body2" color="text.secondary">
                {t('auth.register.hasAccount')}{' '}
                <MuiLink component={Link} to="/login" sx={{ fontWeight: 600 }}>
                  {t('auth.register.loginLink')}
                </MuiLink>
              </Typography>
            </Box>
          </Box>
        </>
      )}

      {registerMutation.isSuccess && (
        <Box sx={{ textAlign: 'center', py: 3 }}>
          <Typography
            variant="h5"
            sx={{ mb: 2, fontWeight: 700, color: 'success.main' }}
          >
            {t('auth.register.successTitle')}
          </Typography>
          <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
            {t('auth.register.successReceived')}
            <br />
            <br />
            {t('auth.register.successPending')}{' '}
            <strong>{t('auth.register.trialLicense')}</strong>.
            <br />
            {t('auth.register.successEmailHint')}
          </Typography>
          <GradientButton
            variant="contained"
            fullWidth
            onClick={() => logout()}
            sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
          >
            {t('auth.register.backToHome')}
          </GradientButton>
        </Box>
      )}
    </AuthCard>
  )
}

export default RegisterPage
