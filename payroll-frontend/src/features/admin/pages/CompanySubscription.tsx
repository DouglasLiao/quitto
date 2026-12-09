import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Box,
  Typography,
  Paper,
  Grid,
  Button,
  FormControl,
  InputLabel,
  Select,
  TextField,
  Chip,
  Card,
  CardContent,
  Alert,
} from '@mui/material'
import { CheckCircle as CheckCircleIcon } from '@mui/icons-material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import {
  getSubscription,
  renewSubscription,
  getCompany,
} from 'src/features/admin/api/superAdminApi'
import { CustomMenuItem } from 'src/shared/components/menu'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { ErrorState, LoadingState } from 'src/shared/components/feedback'
import { useI18n } from 'src/i18n'

const CompanySubscription = () => {
  const { t } = useI18n()
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const queryClient = useQueryClient()
  const companyId = Number(id)

  const [formData, setFormData] = useState({
    plan_type: 'BASIC',
    end_date: '',
  })

  // Fetch Company Info
  const { data: company, isLoading: isLoadingCompany } = useQuery({
    queryKey: queryKeys.companies.detail(companyId),
    queryFn: () => getCompany(companyId),
    enabled: !!companyId,
  })

  // Fetch Subscription
  const { data: subscription, isLoading: isLoadingSub } = useQuery({
    queryKey: queryKeys.subscriptions.detail(companyId),
    queryFn: () => getSubscription(companyId),
    enabled: !!companyId,
  })

  // Update local state when sub loads
  useEffect(() => {
    if (subscription) {
      // eslint-disable-next-line
      setFormData((prev) => {
        if (
          prev.plan_type === subscription.plan_type &&
          prev.end_date === (subscription.end_date || '')
        ) {
          return prev
        }
        return {
          plan_type: subscription.plan_type,
          end_date: subscription.end_date || '',
        }
      })
    }
  }, [subscription])

  // Renew/Update Mutation
  const renewMutation = useMutation({
    mutationFn: (data: { plan_type: string; end_date: string }) =>
      renewSubscription(
        subscription!.id,
        data.plan_type,
        data.end_date || undefined
      ),
    onSuccess: () => {
      toast.success(t('admin.subscription.updatedSuccess'))
      queryClient.invalidateQueries({
        queryKey: queryKeys.subscriptions.detail(companyId),
      })
    },
    onError: (error) => {
      toast.error(extractApiError(error, t('admin.subscription.updateError')))
    },
  })

  const handleSave = () => {
    if (!subscription) {
      toast.warning(t('admin.subscription.notFoundPending'))
      return
    }
    renewMutation.mutate(formData)
  }

  if (isLoadingCompany || isLoadingSub) {
    return <LoadingState label={t('admin.subscription.loading')} />
  }

  if (!company) {
    return <ErrorState message={t('error.company_not_found')} />
  }

  return (
    <PageContainer>
      <PageHeader
        title={t('admin.subscription.title')}
        subtitle={company.name}
        onBack={() => navigate('/super-admin/companies')}
        backLabel={t('admin.companyConfig.backToCompanies')}
      />

      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card variant="outlined">
            <CardContent>
              <Typography variant="h6" gutterBottom>
                {t('admin.subscription.currentStatus')}
              </Typography>

              {!subscription ? (
                <Alert severity="warning">
                  {t('admin.subscription.noneFound')}
                </Alert>
              ) : (
                <Box
                  sx={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 2,
                    mt: 2,
                  }}
                >
                  <Box
                    sx={{ display: 'flex', justifyContent: 'space-between' }}
                  >
                    <Typography color="textSecondary">
                      {t('admin.subscription.planLabel')}
                    </Typography>
                    <Chip
                      label={subscription.plan_type_display}
                      color="primary"
                    />
                  </Box>
                  <Box
                    sx={{ display: 'flex', justifyContent: 'space-between' }}
                  >
                    <Typography color="textSecondary">Status:</Typography>
                    <Chip
                      label={subscription.status_display}
                      color={subscription.is_active ? 'success' : 'error'}
                      icon={
                        subscription.is_active ? <CheckCircleIcon /> : undefined
                      }
                    />
                  </Box>
                  <Box
                    sx={{ display: 'flex', justifyContent: 'space-between' }}
                  >
                    <Typography color="textSecondary">
                      {t('admin.subscription.providersLabel')}
                    </Typography>
                    <Typography fontWeight="bold">
                      {subscription.max_providers === null
                        ? t('admin.subscriptions.unlimited')
                        : subscription.max_providers}
                    </Typography>
                  </Box>
                  <Box
                    sx={{ display: 'flex', justifyContent: 'space-between' }}
                  >
                    <Typography color="textSecondary">
                      {t('admin.subscription.dueDateLabel')}
                    </Typography>
                    <Typography fontWeight="bold">
                      {subscription.end_date
                        ? new Date(subscription.end_date).toLocaleDateString(
                            'pt-BR'
                          )
                        : t('admin.subscriptions.lifetime')}
                    </Typography>
                  </Box>
                  <Box
                    sx={{ display: 'flex', justifyContent: 'space-between' }}
                  >
                    <Typography color="textSecondary">
                      {t('admin.subscription.monthlyValueLabel')}
                    </Typography>
                    <Typography fontWeight="bold" color="success.main">
                      {new Intl.NumberFormat('pt-BR', {
                        style: 'currency',
                        currency: 'BRL',
                      }).format(Number(subscription.price))}
                    </Typography>
                  </Box>
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              {t('admin.subscription.manageTitle')}
            </Typography>
            <Typography variant="body2" color="textSecondary" paragraph>
              {t('admin.subscription.manageSubtitle')}
            </Typography>

            <Grid container spacing={3}>
              <Grid size={{ xs: 12 }}>
                <FormControl fullWidth>
                  <InputLabel>{t('admin.subscriptions.colPlan')}</InputLabel>
                  <Select
                    value={formData.plan_type}
                    label={t('admin.subscriptions.colPlan')}
                    onChange={(e) =>
                      setFormData({ ...formData, plan_type: e.target.value })
                    }
                  >
                    <CustomMenuItem value="BASIC">
                      {t('admin.subscription.planBasic')}
                    </CustomMenuItem>
                    <CustomMenuItem value="PRO">
                      {t('admin.subscription.planPro')}
                    </CustomMenuItem>
                    <CustomMenuItem value="ENTERPRISE">
                      {t('admin.subscription.planEnterprise')}
                    </CustomMenuItem>
                    <CustomMenuItem value="UNLIMITED">
                      {t('admin.subscription.planUnlimited')}
                    </CustomMenuItem>
                  </Select>
                </FormControl>
              </Grid>
              <Grid size={{ xs: 12 }}>
                <TextField
                  label={t('admin.subscription.newEndDate')}
                  type="date"
                  fullWidth
                  slotProps={{ inputLabel: { shrink: true } }}
                  value={formData.end_date}
                  onChange={(e) =>
                    setFormData({ ...formData, end_date: e.target.value })
                  }
                  helperText={t('admin.subscription.newEndDateHelper')}
                />
              </Grid>
              <Grid size={{ xs: 12 }}>
                <Button
                  variant="contained"
                  fullWidth
                  size="large"
                  onClick={handleSave}
                  disabled={!subscription || renewMutation.isPending}
                >
                  {t('admin.subscription.updateButton')}
                </Button>
              </Grid>
            </Grid>
          </Paper>
        </Grid>
      </Grid>
    </PageContainer>
  )
}

export default CompanySubscription
