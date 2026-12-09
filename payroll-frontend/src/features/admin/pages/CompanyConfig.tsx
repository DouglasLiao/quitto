import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Box,
  Typography,
  Paper,
  Grid,
  TextField,
  Button,
  FormControl,
  InputLabel,
  Select,
  Card,
  CardContent,
  Alert,
  Divider,
} from '@mui/material'
import { Save as SaveIcon } from '@mui/icons-material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import {
  getPayrollConfig,
  updatePayrollConfig,
  applyTemplateToCompany,
  getMathTemplates,
  getCompany,
} from 'src/features/admin/api/superAdminApi'
import type {
  PayrollMathTemplate,
  PayrollConfiguration,
  TransportVoucherType,
  BusinessDaysRule,
} from 'src/shared/types'
import { CustomMenuItem } from 'src/shared/components/menu'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { ErrorState, LoadingState } from 'src/shared/components/feedback'
import { useI18n } from 'src/i18n'

const CompanyConfig = () => {
  const { t } = useI18n()
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const queryClient = useQueryClient()
  const companyId = Number(id)

  const [selectedTemplate, setSelectedTemplate] = useState('')
  const [formData, setFormData] = useState({
    overtime_percentage: '',
    night_shift_percentage: '',
    holiday_percentage: '',
    advance_percentage: '',
    transport_voucher_type: 'FIXED' as TransportVoucherType,
    business_days_rule: 'FIXED_30' as BusinessDaysRule,
  })

  // Fetch Company Info
  const { data: company, isLoading: isLoadingCompany } = useQuery({
    queryKey: queryKeys.companies.detail(companyId),
    queryFn: () => getCompany(companyId),
    enabled: !!companyId,
  })

  // Fetch Config
  const { data: config, isLoading: isLoadingConfig } = useQuery({
    queryKey: queryKeys.companies.payrollConfig(companyId),
    queryFn: () => getPayrollConfig(companyId),
    enabled: !!companyId,
  })

  // Fetch Templates
  const { data: templatesResponse } = useQuery({
    queryKey: queryKeys.mathTemplates.list(),
    queryFn: getMathTemplates,
  })
  const templates = templatesResponse?.results || []

  // Update local state when config loads
  useEffect(() => {
    if (config) {
      setFormData({
        overtime_percentage: config.overtime_percentage,
        night_shift_percentage: config.night_shift_percentage,
        holiday_percentage: config.holiday_percentage,
        advance_percentage: config.advance_percentage,
        transport_voucher_type: config.transport_voucher_type,
        business_days_rule: config.business_days_rule,
      })
    }
  }, [config])

  // Auto-select template based on config and available templates
  useEffect(() => {
    if (templates.length > 0) {
      if (config) {
        // Try to find a template that matches the current config
        const matchingTemplate = templates.find(
          (t: PayrollMathTemplate) =>
            t.overtime_percentage === config.overtime_percentage &&
            t.night_shift_percentage === config.night_shift_percentage &&
            t.holiday_percentage === config.holiday_percentage &&
            t.advance_percentage === config.advance_percentage &&
            t.transport_voucher_type === config.transport_voucher_type &&
            t.business_days_rule === config.business_days_rule
        )

        if (matchingTemplate) {
          setSelectedTemplate(String(matchingTemplate.id))
        } else {
          // If the config is customized and doesn't match any, fallback to default
          const defaultTemplate = templates.find(
            (t: PayrollMathTemplate) => t.is_default
          )
          if (defaultTemplate && !selectedTemplate) {
            setSelectedTemplate(String(defaultTemplate.id))
          }
        }
      } else {
        // No config yet, fallback to default template
        const defaultTemplate = templates.find(
          (t: PayrollMathTemplate) => t.is_default
        )
        if (defaultTemplate && !selectedTemplate) {
          setSelectedTemplate(String(defaultTemplate.id))
        }
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [config, templates])

  // Update Mutation
  const updateMutation = useMutation({
    mutationFn: (data: Partial<PayrollConfiguration>) =>
      updatePayrollConfig(config!.id, data),
    onSuccess: () => {
      toast.success(t('admin.companyConfig.updatedSuccess'))
      queryClient.invalidateQueries({
        queryKey: queryKeys.companies.payrollConfig(companyId),
      })
    },
    onError: (error) => {
      toast.error(extractApiError(error, t('admin.companyConfig.updateError')))
    },
  })

  // Apply Template Mutation
  const applyTemplateMutation = useMutation({
    mutationFn: (templateId: number) =>
      applyTemplateToCompany(companyId, templateId),
    onSuccess: () => {
      toast.success(t('admin.companyConfig.templateApplied'))
      queryClient.invalidateQueries({
        queryKey: queryKeys.companies.payrollConfig(companyId),
      })
    },
    onError: (error) => {
      toast.error(
        extractApiError(error, t('admin.companyConfig.templateApplyError'))
      )
    },
  })

  const handleSave = () => {
    if (!config) {
      toast.warning(t('admin.companyConfig.notFoundWarning'))
      return
    }
    updateMutation.mutate(formData)
  }

  const handleApplyTemplate = () => {
    if (selectedTemplate) {
      applyTemplateMutation.mutate(Number(selectedTemplate))
    }
  }

  if (isLoadingCompany || isLoadingConfig) {
    return <LoadingState label={t('admin.companyConfig.loading')} />
  }

  if (!company) {
    return <ErrorState message={t('error.company_not_found')} />
  }

  return (
    <PageContainer>
      <PageHeader
        title={t('admin.companyConfig.title')}
        subtitle={company.name}
        onBack={() => navigate('/super-admin/companies')}
        backLabel={t('admin.companyConfig.backToCompanies')}
      />

      <Grid container spacing={3}>
        {/* Template Selection */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card variant="outlined">
            <CardContent>
              <Typography variant="h6" gutterBottom>
                {t('admin.companyConfig.applyTemplateTitle')}
              </Typography>
              <Typography variant="body2" color="textSecondary" paragraph>
                {t('admin.companyConfig.applyTemplateDesc')}
              </Typography>
              <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
                <FormControl size="small" sx={{ minWidth: 200 }}>
                  <InputLabel>Template</InputLabel>
                  <Select
                    label="Template"
                    value={selectedTemplate}
                    onChange={(e) =>
                      setSelectedTemplate(String(e.target.value))
                    }
                  >
                    {templates.map((tmpl: PayrollMathTemplate) => (
                      <CustomMenuItem key={tmpl.id} value={String(tmpl.id)}>
                        {tmpl.name}{' '}
                        {tmpl.is_default
                          ? t('admin.companyConfig.systemDefaultSuffix')
                          : ''}
                      </CustomMenuItem>
                    ))}
                  </Select>
                </FormControl>
                <Button
                  variant="contained"
                  onClick={handleApplyTemplate}
                  disabled={
                    !selectedTemplate || applyTemplateMutation.isPending
                  }
                >
                  {t('admin.companyConfig.applyButton')}
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Manual Configuration */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 3 }}>
            <Box
              sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}
            >
              <Typography variant="h6">
                {t('admin.companyConfig.calcRulesTitle')}
              </Typography>
              <Button
                variant="contained"
                startIcon={<SaveIcon />}
                onClick={handleSave}
                disabled={updateMutation.isPending || !config}
              >
                {t('admin.companyConfig.saveChanges')}
              </Button>
            </Box>

            {!config && (
              <Alert severity="warning" sx={{ mb: 3 }}>
                {t('admin.companyConfig.uninitializedAlert')}
              </Alert>
            )}

            <Grid container spacing={3}>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label={t('admin.companyConfig.overtimePct')}
                  type="number"
                  fullWidth
                  value={formData.overtime_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      overtime_percentage: e.target.value,
                    })
                  }
                  helperText={t('admin.companyConfig.overtimeHelper')}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label={t('admin.companyConfig.nightPct')}
                  type="number"
                  fullWidth
                  value={formData.night_shift_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      night_shift_percentage: e.target.value,
                    })
                  }
                  helperText={t('admin.companyConfig.nightHelper')}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label={t('admin.companyConfig.holidayPct')}
                  type="number"
                  fullWidth
                  value={formData.holiday_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      holiday_percentage: e.target.value,
                    })
                  }
                  helperText={t('admin.companyConfig.holidayHelper')}
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label={t('admin.companyConfig.advancePct')}
                  type="number"
                  fullWidth
                  value={formData.advance_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      advance_percentage: e.target.value,
                    })
                  }
                  helperText={t('admin.companyConfig.advanceHelper')}
                />
              </Grid>

              <Grid size={{ xs: 12, md: 6 }}>
                <Divider sx={{ my: 1 }} />
              </Grid>

              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>{t('admin.companyConfig.vtType')}</InputLabel>
                  <Select
                    value={formData.transport_voucher_type}
                    label={t('admin.companyConfig.vtType')}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        transport_voucher_type: e.target
                          .value as TransportVoucherType,
                      })
                    }
                  >
                    <CustomMenuItem value="FIXED">
                      {t('admin.companyConfig.vtFixed')}
                    </CustomMenuItem>
                    <CustomMenuItem value="DYNAMIC_PER_DAY">
                      {t('admin.companyConfig.vtDynamicDay')}
                    </CustomMenuItem>
                    <CustomMenuItem value="DYNAMIC_PER_TRIP">
                      {t('admin.companyConfig.vtDynamicTrip')}
                    </CustomMenuItem>
                  </Select>
                </FormControl>
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>
                    {t('admin.companyConfig.businessDaysRule')}
                  </InputLabel>
                  <Select
                    value={formData.business_days_rule}
                    label={t('admin.companyConfig.businessDaysRule')}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        business_days_rule: e.target.value as BusinessDaysRule,
                      })
                    }
                  >
                    <CustomMenuItem value="FIXED_30">
                      {t('admin.companyConfig.ruleFixed30')}
                    </CustomMenuItem>
                    <CustomMenuItem value="WORKALENDAR">
                      {t('admin.companyConfig.ruleWorkalendar')}
                    </CustomMenuItem>
                  </Select>
                </FormControl>
              </Grid>
            </Grid>
          </Paper>
        </Grid>
      </Grid>
    </PageContainer>
  )
}

export default CompanyConfig
