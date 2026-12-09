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

const CompanyConfig = () => {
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
      toast.success('Configuração atualizada com sucesso!')
      queryClient.invalidateQueries({
        queryKey: queryKeys.companies.payrollConfig(companyId),
      })
    },
    onError: (error) => {
      toast.error(extractApiError(error, 'Erro ao atualizar configuração.'))
    },
  })

  // Apply Template Mutation
  const applyTemplateMutation = useMutation({
    mutationFn: (templateId: number) =>
      applyTemplateToCompany(companyId, templateId),
    onSuccess: () => {
      toast.success('Template aplicado com sucesso!')
      queryClient.invalidateQueries({
        queryKey: queryKeys.companies.payrollConfig(companyId),
      })
    },
    onError: (error) => {
      toast.error(extractApiError(error, 'Erro ao aplicar template.'))
    },
  })

  const handleSave = () => {
    if (!config) {
      toast.warning(
        'Configuração não encontrada para esta empresa (feature pending creation).'
      )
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
    return <LoadingState label="Carregando configuração da empresa" />
  }

  if (!company) {
    return <ErrorState message="Empresa não encontrada." />
  }

  return (
    <PageContainer>
      <PageHeader
        title="Configuração de Folha"
        subtitle={company.name}
        onBack={() => navigate('/super-admin/companies')}
        backLabel="Voltar para Empresas"
      />

      <Grid container spacing={3}>
        {/* Template Selection */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card variant="outlined">
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Aplicar Template
              </Typography>
              <Typography variant="body2" color="textSecondary" paragraph>
                Selecione um template pré-definido para aplicar configurações
                padrão rapidamente.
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
                    {templates.map((t: PayrollMathTemplate) => (
                      <CustomMenuItem key={t.id} value={String(t.id)}>
                        {t.name} {t.is_default ? '(Padrão do Sistema)' : ''}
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
                  Aplicar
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
              <Typography variant="h6">Regras de Cálculo</Typography>
              <Button
                variant="contained"
                startIcon={<SaveIcon />}
                onClick={handleSave}
                disabled={updateMutation.isPending || !config}
              >
                Salvar Alterações
              </Button>
            </Box>

            {!config && (
              <Alert severity="warning" sx={{ mb: 3 }}>
                Esta empresa ainda não possui configuração inicializada. Aplique
                um template primeiro.
              </Alert>
            )}

            <Grid container spacing={3}>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label="Percentual Hora Extra (%)"
                  type="number"
                  fullWidth
                  value={formData.overtime_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      overtime_percentage: e.target.value,
                    })
                  }
                  helperText="Ex: 50 para 50%"
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label="Percentual Hora Noturna (%)"
                  type="number"
                  fullWidth
                  value={formData.night_shift_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      night_shift_percentage: e.target.value,
                    })
                  }
                  helperText="Ex: 20 para 20%"
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label="Percentual de Feriado (%)"
                  type="number"
                  fullWidth
                  value={formData.holiday_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      holiday_percentage: e.target.value,
                    })
                  }
                  helperText="Ex: 100 para 100%"
                />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField
                  label="Percentual de Adiantamento (%)"
                  type="number"
                  fullWidth
                  value={formData.advance_percentage}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      advance_percentage: e.target.value,
                    })
                  }
                  helperText="Padrão para novos prestadores"
                />
              </Grid>

              <Grid size={{ xs: 12, md: 6 }}>
                <Divider sx={{ my: 1 }} />
              </Grid>

              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>Tipo de Vale Transporte</InputLabel>
                  <Select
                    value={formData.transport_voucher_type}
                    label="Tipo de Vale Transporte"
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        transport_voucher_type: e.target
                          .value as TransportVoucherType,
                      })
                    }
                  >
                    <CustomMenuItem value="FIXED">
                      Fixo (Valor Integrado)
                    </CustomMenuItem>
                    <CustomMenuItem value="DYNAMIC_PER_DAY">
                      Dinâmico (Calculado por dia)
                    </CustomMenuItem>
                    <CustomMenuItem value="DYNAMIC_PER_TRIP">
                      Dinâmico (Por viagem)
                    </CustomMenuItem>
                  </Select>
                </FormControl>
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>Regra de Dias Úteis</InputLabel>
                  <Select
                    value={formData.business_days_rule}
                    label="Regra de Dias Úteis"
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        business_days_rule: e.target.value as BusinessDaysRule,
                      })
                    }
                  >
                    <CustomMenuItem value="FIXED_30">
                      Comercial (30 dias fixo)
                    </CustomMenuItem>
                    <CustomMenuItem value="WORKALENDAR">
                      Calendário (Dias reais do mês)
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
