import { useState } from 'react'
import {
  Box,
  TextField,
  Typography,
  Alert,
  useTheme,
  alpha,
} from '@mui/material'
import { Link, useSearchParams } from 'react-router-dom'
import { authApi } from 'src/features/auth/api/authApi'
import { useMutation } from '@tanstack/react-query'
import { AxiosError } from 'axios'
import { extractApiError } from 'src/shared/api/apiError'
import AuthCard from 'src/shared/components/auth/AuthCard'
import GradientButton from 'src/shared/components/auth/GradientButton'

const ResetPasswordPage = () => {
  const theme = useTheme()
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')
  const [passwords, setPasswords] = useState({ new: '', confirm: '' })
  const [success, setSuccess] = useState(false)

  const resetMutation = useMutation<void, AxiosError<any>, typeof passwords>({
    mutationFn: async (data: typeof passwords) => {
      await authApi.confirmPasswordReset(token || '', data.new, data.confirm)
    },
    onSuccess: () => {
      setSuccess(true)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!token) return
    if (passwords.new !== passwords.confirm) {
      alert('As senhas não conferem')
      return
    }
    resetMutation.mutate(passwords)
  }

  if (!token) {
    return (
      <AuthCard>
        <Alert severity="error" sx={{ mb: 3 }}>
          Link inválido ou expirado. Verifique o email recebido ou solicite um
          novo link.
        </Alert>
        <GradientButton
          component={Link}
          to="/login"
          fullWidth
          variant="contained"
          size="large"
          sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
        >
          Voltar para Login
        </GradientButton>
      </AuthCard>
    )
  }

  return (
    <AuthCard>
            <Typography
              component="h1"
              variant="h4"
              sx={{ mb: 1, fontWeight: 700, textAlign: 'center' }}
            >
              Nova Senha
            </Typography>

            {success ? (
              <Box sx={{ width: '100%', textAlign: 'center' }}>
                <Alert severity="success" sx={{ mb: 3, mt: 2 }}>
                  Sua senha foi redefinida com sucesso!
                </Alert>
                <GradientButton
                  component={Link}
                  to="/login"
                  variant="contained"
                  fullWidth
                  size="large"
                  sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
                >
                  Acessar minha conta
                </GradientButton>
              </Box>
            ) : (
              <Box
                component="form"
                onSubmit={handleSubmit}
                sx={{ width: '100%', mt: 1 }}
              >
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 3, textAlign: 'center' }}
                >
                  Crie uma senha forte com no mínimo 8 caracteres.
                </Typography>

                {resetMutation.isError && (
                  <Alert severity="error" sx={{ mb: 2 }}>
                    {extractApiError(resetMutation.error)}
                  </Alert>
                )}

                <TextField
                  margin="normal"
                  required
                  fullWidth
                  name="password"
                  label="Nova Senha"
                  type="password"
                  id="password"
                  value={passwords.new}
                  onChange={(e) =>
                    setPasswords({ ...passwords, new: e.target.value })
                  }
                  disabled={resetMutation.isPending}
                  sx={{
                    mb: 2,
                    '& .MuiOutlinedInput-root': {
                      backgroundColor: alpha(
                        theme.palette.background.paper,
                        0.9
                      ),
                      '& fieldset': {
                        borderColor: alpha(theme.palette.common.black, 0.23),
                      },
                      '&:hover fieldset': {
                        borderColor: alpha(theme.palette.common.black, 0.5),
                      },
                      '&.Mui-focused fieldset': {
                        borderColor: theme.palette.primary.main,
                      },
                    },
                  }}
                />

                <TextField
                  margin="normal"
                  required
                  fullWidth
                  name="confirmPassword"
                  label="Confirmar Nova Senha"
                  type="password"
                  id="confirmPassword"
                  value={passwords.confirm}
                  onChange={(e) =>
                    setPasswords({ ...passwords, confirm: e.target.value })
                  }
                  disabled={resetMutation.isPending}
                  sx={{
                    mb: 3,
                    '& .MuiOutlinedInput-root': {
                      backgroundColor: alpha(
                        theme.palette.background.paper,
                        0.9
                      ),
                      '& fieldset': {
                        borderColor: alpha(theme.palette.common.black, 0.23),
                      },
                      '&:hover fieldset': {
                        borderColor: alpha(theme.palette.common.black, 0.5),
                      },
                      '&.Mui-focused fieldset': {
                        borderColor: theme.palette.primary.main,
                      },
                    },
                  }}
                />

                <GradientButton
                  type="submit"
                  fullWidth
                  variant="contained"
                  size="large"
                  disabled={resetMutation.isPending}
                  sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
                >
                  {resetMutation.isPending
                    ? 'Salvando...'
                    : 'Definir Nova Senha'}
                </GradientButton>
              </Box>
            )}
    </AuthCard>
  )
}

export default ResetPasswordPage
