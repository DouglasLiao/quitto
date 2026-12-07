import { useState } from 'react'
import {
  Box,
  TextField,
  Typography,
  Alert,
  Link as MuiLink,
  useTheme,
  alpha,
} from '@mui/material'
import { Link } from 'react-router-dom'
import { authApi } from 'src/features/auth/api/authApi'
import { useMutation } from '@tanstack/react-query'
import { extractApiError } from 'src/shared/api/apiError'
import AuthCard from 'src/shared/components/auth/AuthCard'
import GradientButton from 'src/shared/components/auth/GradientButton'

const ForgotPasswordPage = () => {
  const theme = useTheme()
  const [email, setEmail] = useState('')
  const [success, setSuccess] = useState(false)

  const resetMutation = useMutation({
    mutationFn: (email: string) => authApi.requestPasswordReset(email),
    onSuccess: () => {
      setSuccess(true)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    resetMutation.mutate(email)
  }

  return (
    <AuthCard>
      <Typography
        component="h1"
        variant="h4"
        sx={{ mb: 1, fontWeight: 700, textAlign: 'center' }}
      >
        Recuperar Senha
      </Typography>

            {success ? (
              <Box sx={{ width: '100%', textAlign: 'center' }}>
                <Alert severity="success" sx={{ mb: 3, mt: 2 }}>
                  Se o email estiver cadastrado, enviamos as instruções para
                  você.
                </Alert>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 3 }}
                >
                  Verifique sua caixa de entrada (e spam).
                </Typography>
                <GradientButton
                  component={Link}
                  to="/login"
                  variant="contained"
                  fullWidth
                  size="large"
                  sx={{ py: 1.5, fontSize: '1rem', fontWeight: 600 }}
                >
                  Voltar para Login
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
                  Digite seu email abaixo e enviaremos um link seguro para você
                  redefinir sua senha.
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
                  id="email"
                  label="Endereço de Email"
                  name="email"
                  autoComplete="email"
                  autoFocus
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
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
                    ? 'Enviando...'
                    : 'Enviar Link de Recuperação'}
                </GradientButton>

                <Box sx={{ textAlign: 'center', mt: 3 }}>
                  <MuiLink
                    component={Link}
                    to="/login"
                    variant="body2"
                    sx={{
                      color: theme.palette.primary.main,
                      textDecoration: 'none',
                      fontWeight: 600,
                      '&:hover': {
                        textDecoration: 'underline',
                      },
                    }}
                  >
                    Voltar para Login
                  </MuiLink>
                </Box>
              </Box>
            )}
    </AuthCard>
  )
}

export default ForgotPasswordPage
