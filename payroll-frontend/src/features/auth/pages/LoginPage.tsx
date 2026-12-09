import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { extractApiError } from 'src/shared/api/apiError'
import {
  Box,
  Card,
  CardContent,
  TextField,
  Button,
  Typography,
  Alert,
  CircularProgress,
  InputAdornment,
  IconButton,
  Fade,
  useTheme,
  alpha,
} from '@mui/material'
import { Visibility, VisibilityOff, Email, Lock } from '@mui/icons-material'
import { Link } from 'react-router-dom'
import { useAuth } from 'src/features/auth/context/AuthContext'
import { useI18n } from 'src/i18n'

export default function LoginPage() {
  const { t } = useI18n()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const theme = useTheme()

  const { login } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const user = await login(email, password)

      // Redirect based on role
      if (user.role === 'SUPER_ADMIN') {
        navigate('/super-admin')
      } else if (user.role === 'PROVIDER') {
        navigate('/provider')
      } else {
        // Customer Admin
        navigate('/')
      }
    } catch (err: unknown) {
      setError(extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <Box
      sx={{
        minHeight: '100vh',
        width: '100%',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundImage: 'url(/office-team.png)',
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        position: 'relative',
        '&::before': {
          content: '""',
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: alpha(theme.palette.common.black, 0.4), // Dark overlay for better contrast
          zIndex: 1,
        },
      }}
    >
      <Fade in timeout={800}>
        <Card
          sx={{
            maxWidth: 450,
            width: '90%',
            position: 'relative',
            zIndex: 2,
            backgroundColor: alpha(theme.palette.background.paper, 0.9), // Translucent background
            backdropFilter: 'blur(10px)', // Glass effect
            boxShadow: `0 8px 32px ${alpha(theme.palette.common.black, 0.2)}`,
            borderRadius: 2,
          }}
        >
          <CardContent sx={{ p: 4 }}>
            {/* Logo/Title */}
            <Box sx={{ textAlign: 'center', mb: 4 }}>
              <Box
                component="img"
                src="/logo.png"
                alt={t('auth.login.logoAlt')}
                sx={{
                  width: 100,
                  height: 100,
                  mx: 'auto',
                  mb: 2,
                }}
              />
              <Typography
                variant="h4"
                fontWeight="bold"
                gutterBottom
                color="primary"
              >
                {t('auth.login.title')}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t('auth.login.subtitle')}
              </Typography>
            </Box>

            {/* Form */}
            <form onSubmit={handleSubmit}>
              {error && (
                <Alert severity="error" sx={{ mb: 3 }}>
                  {error}
                </Alert>
              )}

              <TextField
                fullWidth
                label="Email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                autoFocus
                sx={{
                  mb: 2,
                  '& .MuiOutlinedInput-root': {
                    backgroundColor: alpha(theme.palette.background.paper, 0.9),
                    '& fieldset': {
                      borderColor: alpha(theme.palette.text.primary, 0.23),
                    },
                    '&:hover fieldset': {
                      borderColor: alpha(theme.palette.text.primary, 0.5),
                    },
                    '&.Mui-focused fieldset': {
                      borderColor: theme.palette.primary.main,
                    },
                  },
                  '& .MuiInputLabel-root': {
                    color: theme.palette.text.secondary,
                    '&.Mui-focused': {
                      color: theme.palette.primary.main,
                    },
                  },
                  '& .MuiInputBase-input': {
                    color: theme.palette.text.primary,
                    // Force white background on browser autocomplete
                    '&:-webkit-autofill': {
                      WebkitBoxShadow: `0 0 0 100px ${alpha(theme.palette.background.paper, 0.9)} inset`,
                      WebkitTextFillColor: theme.palette.text.primary,
                    },
                    '&:-webkit-autofill:hover': {
                      WebkitBoxShadow: `0 0 0 100px ${alpha(theme.palette.background.paper, 0.9)} inset`,
                      WebkitTextFillColor: theme.palette.text.primary,
                    },
                    '&:-webkit-autofill:focus': {
                      WebkitBoxShadow: `0 0 0 100px ${alpha(theme.palette.background.paper, 0.9)} inset`,
                      WebkitTextFillColor: theme.palette.text.primary,
                    },
                    '&:-webkit-autofill:active': {
                      WebkitBoxShadow: `0 0 0 100px ${alpha(theme.palette.background.paper, 0.9)} inset`,
                      WebkitTextFillColor: theme.palette.text.primary,
                    },
                  },
                }}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <Email sx={{ color: theme.palette.text.secondary }} />
                      </InputAdornment>
                    ),
                  },
                }}
              />

              <TextField
                fullWidth
                label="Senha"
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                sx={{
                  mb: 3,
                  '& .MuiOutlinedInput-root': {
                    backgroundColor: alpha(theme.palette.background.paper, 0.9),
                    '& fieldset': {
                      borderColor: alpha(theme.palette.text.primary, 0.23),
                    },
                    '&:hover fieldset': {
                      borderColor: alpha(theme.palette.text.primary, 0.5),
                    },
                    '&.Mui-focused fieldset': {
                      borderColor: theme.palette.primary.main,
                    },
                  },
                  '& .MuiInputLabel-root': {
                    color: theme.palette.text.secondary,
                    '&.Mui-focused': {
                      color: theme.palette.primary.main,
                    },
                  },
                  '& .MuiInputBase-input': {
                    color: theme.palette.text.primary,
                  },
                }}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <Lock sx={{ color: theme.palette.text.secondary }} />
                      </InputAdornment>
                    ),
                    endAdornment: (
                      <InputAdornment position="end">
                        <IconButton
                          aria-label={
                            showPassword ? 'Ocultar senha' : 'Mostrar senha'
                          }
                          onClick={() => setShowPassword(!showPassword)}
                          edge="end"
                          sx={{ color: theme.palette.text.secondary }}
                        >
                          {showPassword ? <VisibilityOff /> : <Visibility />}
                        </IconButton>
                      </InputAdornment>
                    ),
                  },
                }}
              />

              <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 2 }}>
                <Link
                  to="/forgot-password"
                  style={{
                    color: theme.palette.primary.main,
                    textDecoration: 'none',
                    fontSize: '0.875rem',
                    fontWeight: 500,
                  }}
                >
                  {t('auth.login.forgotPassword')}
                </Link>
              </Box>

              <Button
                fullWidth
                type="submit"
                variant="contained"
                size="large"
                disabled={loading}
                sx={{
                  py: 1.5,
                  textTransform: 'none',
                  fontSize: '1rem',
                  fontWeight: 600,
                  background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
                  '&:hover': {
                    background: `linear-gradient(135deg, ${theme.palette.primary.dark} 0%, ${theme.palette.primary.main} 100%)`,
                  },
                }}
              >
                {loading ? (
                  <CircularProgress size={24} color="inherit" />
                ) : (
                  t('auth.login.submit')
                )}
              </Button>
            </form>

            {/* Footer */}
            <Box sx={{ mt: 3, textAlign: 'center' }}>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                {t('auth.login.noAccount')}{' '}
                <Link to="/register" style={{ fontWeight: 600 }}>
                  {t('auth.login.registerLink')}
                </Link>
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {t('auth.login.copyright')}
              </Typography>
            </Box>
          </CardContent>
        </Card>
      </Fade>
    </Box>
  )
}
