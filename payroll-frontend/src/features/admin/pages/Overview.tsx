import { Grid, Card, CardContent, Typography, Box } from '@mui/material'
import {
  Business,
  People,
  Receipt,
  AttachMoney,
  Description,
} from '@mui/icons-material'
import { useQuery } from '@tanstack/react-query'
import { getSuperAdminStats } from 'src/features/admin/api/superAdminApi'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { ErrorState, LoadingState } from 'src/shared/components/feedback'
import { useI18n } from 'src/i18n'

const Overview = () => {
  const { t } = useI18n()
  const {
    data: stats,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: queryKeys.superAdmin.stats(),
    queryFn: getSuperAdminStats,
  })

  if (isLoading) {
    return <LoadingState label={t('admin.overview.loading')} />
  }

  if (error) {
    return (
      <ErrorState
        message={extractApiError(error, t('admin.overview.error'))}
        onRetry={refetch}
      />
    )
  }

  const statCards = [
    {
      title: t('admin.overview.companies'),
      value: stats?.total_companies || 0,
      icon: <Business sx={{ fontSize: 40, color: 'primary.main' }} />,
      color: 'primary.light',
    },
    {
      title: t('admin.overview.providers'),
      value: stats?.total_providers || 0,
      icon: <People sx={{ fontSize: 40, color: 'info.main' }} />,
      color: 'info.light',
    },
    {
      title: t('admin.overview.activeSubscriptions'),
      value: stats?.active_subscriptions || 0,
      icon: <Receipt sx={{ fontSize: 40, color: 'success.main' }} />,
      color: 'success.light',
    },
    {
      title: t('admin.overview.mrr'),
      value: new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL',
      }).format(stats?.mrr || 0),
      icon: <AttachMoney sx={{ fontSize: 40, color: 'warning.main' }} />,
      color: 'warning.light',
    },
    {
      title: t('admin.overview.pendingApprovals'),
      value: stats?.pending_approvals || 0,
      icon: <Description sx={{ fontSize: 40, color: 'error.main' }} />,
      color: 'error.light',
    },
  ]

  return (
    <PageContainer>
      <PageHeader
        title={t('admin.overview.title')}
        subtitle={t('admin.overview.subtitle')}
      />

      <Grid container spacing={3}>
        {statCards.map((card, index) => (
          <Grid size={{ xs: 12, md: 6 }} key={index}>
            <Card
              sx={{ height: '100%', position: 'relative', overflow: 'visible' }}
            >
              <CardContent>
                <Box
                  sx={{
                    position: 'absolute',
                    top: -20,
                    right: 20,
                    width: 60,
                    height: 60,
                    borderRadius: 3,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    bgcolor: 'background.paper',
                    boxShadow: 3,
                  }}
                >
                  {card.icon}
                </Box>
                <Typography
                  color="textSecondary"
                  gutterBottom
                  variant="overline"
                >
                  {card.title}
                </Typography>
                <Typography
                  variant="h4"
                  component="div"
                  sx={{ mt: 2, fontWeight: 'medium' }}
                >
                  {card.value}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>
    </PageContainer>
  )
}

export default Overview
