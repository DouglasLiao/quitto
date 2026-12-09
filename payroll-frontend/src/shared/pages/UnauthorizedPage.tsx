import { Box, Typography, Button } from '@mui/material'
import { useNavigate } from 'react-router-dom'
import { Block } from '@mui/icons-material'
import { useI18n } from 'src/i18n'

export default function UnauthorizedPage() {
  const navigate = useNavigate()
  const { t } = useI18n()

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        p: 3,
      }}
    >
      <Block sx={{ fontSize: 80, color: 'error.main', mb: 2 }} />
      <Typography variant="h4" gutterBottom>
        {t('pages.unauthorized.title')}
      </Typography>
      <Typography variant="body1" color="text.secondary" sx={{ mb: 3 }}>
        {t('pages.unauthorized.description')}
      </Typography>
      <Button variant="contained" onClick={() => navigate('/')}>
        {t('common.backToHome')}
      </Button>
    </Box>
  )
}
