import { useState } from 'react'
import {
  Box,
  Typography,
  Button,
  Grid,
  TextField,
  CircularProgress,
  Card,
  CardContent,
  CardHeader,
  Divider,
} from '@mui/material'
import { DatePicker } from '@mui/x-date-pickers/DatePicker'
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider'
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs'
import dayjs, { Dayjs } from 'dayjs'
import 'dayjs/locale/pt-br'
import {
  downloadMonthlyReport,
  sendReportEmail,
} from 'src/features/dashboard/api/dashboardApi'
import { useToast } from 'src/shared/hooks/useToast'
import { useI18n } from 'src/i18n'
import {
  Description as DescriptionIcon,
  Email as EmailIcon,
  Download as DownloadIcon,
} from '@mui/icons-material'

const Reports = () => {
  const [selectedDate, setSelectedDate] = useState<Dayjs | null>(dayjs())
  const [email, setEmail] = useState('')
  const [isDownloading, setIsDownloading] = useState(false)
  const [isSendingEmail, setIsSendingEmail] = useState(false)
  const toast = useToast()
  const { t } = useI18n()

  const handleDownload = async () => {
    if (!selectedDate) return

    try {
      const month = selectedDate.format('MM/YYYY')
      const currentMonth = dayjs()

      // Check if selected month is the current month or in the future
      if (
        selectedDate.isAfter(currentMonth, 'month') ||
        selectedDate.isSame(currentMonth, 'month')
      ) {
        toast.warning(t('reports.toasts.monthNotFinished'))
        return
      }

      setIsDownloading(true)
      await downloadMonthlyReport(month)

      toast.success(t('reports.toasts.downloadSuccess'))
    } catch {
      toast.error(t('reports.toasts.downloadError'))
    } finally {
      setIsDownloading(false)
    }
  }

  const handleSendEmail = async () => {
    if (!selectedDate) return

    try {
      setIsSendingEmail(true)
      const month = selectedDate.format('MM/YYYY')

      // Check if selected month is the current month or in the future
      if (
        selectedDate.isAfter(dayjs(), 'month') ||
        selectedDate.isSame(dayjs(), 'month')
      ) {
        toast.warning(t('reports.toasts.monthNotFinished'))
        return
      }

      await sendReportEmail(month, email || undefined)

      toast.success(
        t('reports.toasts.emailSuccess', {
          email: email || t('reports.toasts.emailFallback'),
        })
      )
      setEmail('')
    } catch {
      toast.error(t('reports.toasts.emailError'))
    } finally {
      setIsSendingEmail(false)
    }
  }

  return (
    <Box sx={{ maxWidth: '100%', width: '100%', mt: 4 }}>
      {/* Header */}
      <Box sx={{ mb: 4 }}>
        <Typography
          variant="h4"
          component="h1"
          gutterBottom
          sx={{ fontWeight: 'bold', color: 'primary.main' }}
        >
          {t('reports.title')}
        </Typography>
        <Typography variant="subtitle1" color="text.secondary">
          {t('reports.subtitle')}
        </Typography>
      </Box>

      <Grid container spacing={3}>
        {/* Selection Card */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card
            elevation={0}
            sx={{ border: '1px solid', borderColor: 'divider', height: '100%' }}
          >
            <CardHeader
              title={t('reports.period.title')}
              subheader={t('reports.period.subtitle')}
              avatar={<DescriptionIcon color="primary" />}
            />
            <Divider />
            <CardContent>
              <LocalizationProvider
                dateAdapter={AdapterDayjs}
                adapterLocale="pt-br"
              >
                <DatePicker
                  label={t('reports.period.label')}
                  views={['month', 'year']}
                  format="MM/YYYY"
                  value={selectedDate}
                  onChange={(newValue) => setSelectedDate(newValue)}
                  slotProps={{
                    textField: {
                      fullWidth: true,
                      helperText: t('reports.period.helper'),
                    },
                  }}
                />
              </LocalizationProvider>
            </CardContent>
          </Card>
        </Grid>

        {/* Actions Card */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card
            elevation={0}
            sx={{ border: '1px solid', borderColor: 'divider', height: '100%' }}
          >
            <CardHeader
              title={t('reports.actions.title')}
              subheader={t('reports.actions.subtitle')}
              avatar={<DownloadIcon color="primary" />}
            />
            <Divider />
            <CardContent>
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                <Button
                  variant="contained"
                  size="large"
                  fullWidth
                  startIcon={
                    isDownloading ? (
                      <CircularProgress size={20} color="inherit" />
                    ) : (
                      <DownloadIcon />
                    )
                  }
                  onClick={handleDownload}
                  disabled={isDownloading || !selectedDate}
                  sx={{ height: 48 }}
                >
                  {isDownloading
                    ? t('reports.actions.downloading')
                    : t('reports.actions.download')}
                </Button>

                <Divider>{t('common.or')}</Divider>

                <Box
                  sx={{
                    display: 'flex',
                    gap: 2,
                    alignItems: 'flex-start',
                    flexDirection: { xs: 'column', sm: 'row' },
                  }}
                >
                  <TextField
                    label={t('reports.actions.altEmailLabel')}
                    placeholder={t('reports.actions.altEmailPlaceholder')}
                    fullWidth
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    size="medium"
                    InputProps={{
                      startAdornment: (
                        <EmailIcon color="action" sx={{ mr: 1 }} />
                      ),
                    }}
                  />
                  <Button
                    variant="outlined"
                    size="large"
                    startIcon={
                      isSendingEmail ? (
                        <CircularProgress size={20} />
                      ) : (
                        <EmailIcon />
                      )
                    }
                    onClick={handleSendEmail}
                    disabled={isSendingEmail || !selectedDate}
                    sx={{ height: 56, minWidth: 160, whiteSpace: 'nowrap' }}
                  >
                    {isSendingEmail
                      ? t('reports.actions.sendingEmail')
                      : t('reports.actions.sendEmail')}
                  </Button>
                </Box>
                <Typography
                  variant="caption"
                  color="text.secondary"
                  sx={{ display: 'block', mt: -2 }}
                >
                  {t('reports.actions.emailHint')}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  )
}

export default Reports
