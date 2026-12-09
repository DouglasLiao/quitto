import { useState } from 'react'
import {
  Box,
  Typography,
  Button,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Grid,
  FormControl,
  InputLabel,
  Select,
} from '@mui/material'
import { CustomMenuItem } from 'src/shared/components/menu'
import { GenericTable } from 'src/shared/components/table'
import {
  Add as AddIcon,
  Edit as EditIcon,
  Delete as DeleteIcon,
  Visibility as VisibilityIcon,
} from '@mui/icons-material'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import { useConfirmDialog } from 'src/shared/hooks/useConfirmDialog'
import {
  getMathTemplates,
  createMathTemplate,
  updateMathTemplate,
  deleteMathTemplate,
} from 'src/features/admin/api/superAdminApi'
import type {
  PayrollMathTemplate,
  TransportVoucherType,
  BusinessDaysRule,
} from 'src/shared/types'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { useI18n } from 'src/i18n'

const MathTemplateManager = () => {
  const { t } = useI18n()
  const [openDialog, setOpenDialog] = useState(false)
  const [selectedTemplate, setSelectedTemplate] =
    useState<PayrollMathTemplate | null>(null)
  const toast = useToast()
  const queryClient = useQueryClient()
  const { confirm, confirmDialog } = useConfirmDialog()

  const [formData, setFormData] = useState({
    name: '',
    description: '',
    overtime_percentage: '',
    night_shift_percentage: '',
    holiday_percentage: '',
    advance_percentage: '',
    transport_voucher_type: 'FIXED' as TransportVoucherType,
    business_days_rule: 'FIXED_30' as BusinessDaysRule,
  })

  // Fetch Templates
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.mathTemplates.list(),
    queryFn: getMathTemplates,
  })

  const templates = data?.results || []

  const resetForm = () => {
    setFormData({
      name: '',
      description: '',
      overtime_percentage: '',
      night_shift_percentage: '',
      holiday_percentage: '',
      advance_percentage: '',
      transport_voucher_type: 'FIXED',
      business_days_rule: 'FIXED_30',
    })
    setSelectedTemplate(null)
  }

  const handleOpenCreate = () => {
    resetForm()
    setOpenDialog(true)
  }

  const handleOpenEdit = (template: PayrollMathTemplate) => {
    setSelectedTemplate(template)
    setFormData({
      name: template.name,
      description: template.description || '',
      overtime_percentage: template.overtime_percentage,
      night_shift_percentage: template.night_shift_percentage,
      holiday_percentage: template.holiday_percentage,
      advance_percentage: template.advance_percentage,
      transport_voucher_type: template.transport_voucher_type,
      business_days_rule: template.business_days_rule,
    })
    setOpenDialog(true)
  }

  // Create Mutation
  const createMutation = useMutation({
    mutationFn: createMathTemplate,
    onSuccess: () => {
      toast.success(t('admin.templates.createdSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.mathTemplates.all })
      setOpenDialog(false)
    },
    onError: (error) =>
      toast.error(extractApiError(error, t('admin.templates.createError'))),
  })

  // Update Mutation
  const updateMutation = useMutation({
    mutationFn: (data: Partial<PayrollMathTemplate>) =>
      updateMathTemplate(selectedTemplate!.id, data),
    onSuccess: () => {
      toast.success(t('admin.templates.updatedSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.mathTemplates.all })
      setOpenDialog(false)
    },
    onError: (error) =>
      toast.error(extractApiError(error, t('admin.templates.updateError'))),
  })

  // Delete Mutation
  const deleteMutation = useMutation({
    mutationFn: deleteMathTemplate,
    onSuccess: () => {
      toast.success(t('admin.templates.deletedSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.mathTemplates.all })
    },
    onError: (error) =>
      toast.error(extractApiError(error, t('admin.templates.deleteError'))),
  })

  const handleSubmit = () => {
    if (selectedTemplate) {
      updateMutation.mutate(formData)
    } else {
      createMutation.mutate(formData)
    }
  }

  const handleDelete = async (id: number) => {
    const ok = await confirm({
      title: t('admin.templates.deleteTitle'),
      message: t('admin.templates.deleteMessage'),
      confirmLabel: t('common.delete'),
      severity: 'error',
    })
    if (ok) deleteMutation.mutate(id)
  }

  return (
    <PageContainer>
      {confirmDialog}
      <PageHeader
        title={t('admin.templates.title')}
        subtitle={t('admin.templates.subtitle')}
        actions={
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            onClick={handleOpenCreate}
          >
            {t('admin.templates.newTemplate')}
          </Button>
        }
      />

      <GenericTable<PayrollMathTemplate>
        data={templates}
        loading={isLoading}
        keyExtractor={(tmpl) => tmpl.id}
        emptyMessage={t('admin.templates.empty')}
        columns={[
          {
            id: 'name',
            label: t('providers.colName'),
            render: (tmpl) => (
              <>
                <Typography
                  variant="subtitle2"
                  sx={{ display: 'flex', alignItems: 'center' }}
                >
                  {tmpl.name}
                  {tmpl.is_default && (
                    <Box
                      component="span"
                      sx={{
                        ml: 1,
                        px: 1,
                        py: 0.25,
                        bgcolor: 'primary.main',
                        color: 'primary.contrastText',
                        borderRadius: 1,
                        fontSize: '0.65rem',
                        fontWeight: 'bold',
                        textTransform: 'uppercase',
                      }}
                    >
                      {t('admin.templates.defaultBadge')}
                    </Box>
                  )}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {tmpl.description}
                </Typography>
              </>
            ),
          },
          {
            id: 'overtime_percentage',
            label: t('admin.templates.colOvertime'),
            render: (tmpl) => `${tmpl.overtime_percentage}%`,
          },
          {
            id: 'holiday_percentage',
            label: t('admin.templates.colHoliday'),
            render: (tmpl) => `${tmpl.holiday_percentage}%`,
          },
          {
            id: 'night_shift_percentage',
            label: t('admin.templates.colNight'),
            render: (tmpl) => `${tmpl.night_shift_percentage}%`,
          },
          {
            id: 'advance_percentage',
            label: t('admin.templates.colAdvance'),
            render: (tmpl) => `${tmpl.advance_percentage}%`,
          },
          {
            id: 'transport_voucher_type',
            label: 'VT',
            accessor: 'transport_voucher_type',
          },
          {
            id: 'actions',
            label: t('common.actions'),
            align: 'right',
            render: (tmpl) => (
              <>
                <IconButton
                  size="small"
                  aria-label={`${
                    tmpl.is_default
                      ? t('admin.templates.view')
                      : t('common.edit')
                  } template ${tmpl.name}`}
                  onClick={() => handleOpenEdit(tmpl)}
                  title={
                    tmpl.is_default
                      ? t('admin.templates.view')
                      : t('common.edit')
                  }
                >
                  {tmpl.is_default ? <VisibilityIcon /> : <EditIcon />}
                </IconButton>
                <IconButton
                  size="small"
                  color="error"
                  aria-label={`${t('common.delete')} template ${tmpl.name}`}
                  onClick={() => handleDelete(tmpl.id)}
                  disabled={tmpl.is_default}
                  title={
                    tmpl.is_default
                      ? t('admin.templates.cannotDeleteDefault')
                      : t('common.delete')
                  }
                >
                  <DeleteIcon />
                </IconButton>
              </>
            ),
          },
        ]}
      />

      {/* Dialog */}
      <Dialog
        open={openDialog}
        onClose={() => setOpenDialog(false)}
        maxWidth="md"
        fullWidth
        aria-labelledby="math-template-dialog-title"
      >
        <DialogTitle id="math-template-dialog-title">
          {selectedTemplate?.is_default
            ? t('admin.templates.viewDefaultTitle')
            : selectedTemplate
              ? t('admin.templates.editTitle')
              : t('admin.templates.newTemplate')}
        </DialogTitle>
        <DialogContent dividers>
          <Grid container spacing={2} sx={{ pt: 1 }}>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('admin.templates.nameLabel')}
                fullWidth
                disabled={!!selectedTemplate?.is_default}
                value={formData.name}
                onChange={(e) =>
                  setFormData({ ...formData, name: e.target.value })
                }
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label={t('admin.templates.description')}
                fullWidth
                multiline
                rows={2}
                disabled={!!selectedTemplate?.is_default}
                value={formData.description}
                onChange={(e) =>
                  setFormData({ ...formData, description: e.target.value })
                }
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <TextField
                label={t('admin.templates.overtimeLabel')}
                type="number"
                fullWidth
                disabled={!!selectedTemplate?.is_default}
                value={formData.overtime_percentage}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    overtime_percentage: e.target.value,
                  })
                }
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <TextField
                label={t('admin.templates.holidayLabel')}
                type="number"
                fullWidth
                disabled={!!selectedTemplate?.is_default}
                value={formData.holiday_percentage}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    holiday_percentage: e.target.value,
                  })
                }
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <TextField
                label={t('admin.templates.nightShift')}
                type="number"
                fullWidth
                disabled={!!selectedTemplate?.is_default}
                value={formData.night_shift_percentage}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    night_shift_percentage: e.target.value,
                  })
                }
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <TextField
                label={t('admin.templates.defaultAdvance')}
                type="number"
                fullWidth
                disabled={!!selectedTemplate?.is_default}
                value={formData.advance_percentage}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    advance_percentage: e.target.value,
                  })
                }
              />
            </Grid>
            <Grid size={{ xs: 6 }}>
              <FormControl fullWidth>
                <InputLabel>{t('admin.companyConfig.vtType')}</InputLabel>
                <Select
                  value={formData.transport_voucher_type}
                  label={t('admin.companyConfig.vtType')}
                  disabled={!!selectedTemplate?.is_default}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      transport_voucher_type: e.target
                        .value as TransportVoucherType,
                    })
                  }
                >
                  <CustomMenuItem value="FIXED">
                    {t('admin.templates.vtFixed')}
                  </CustomMenuItem>
                  <CustomMenuItem value="DYNAMIC_PER_DAY">
                    {t('admin.templates.vtDynamicDay')}
                  </CustomMenuItem>
                  <CustomMenuItem value="DYNAMIC_PER_TRIP">
                    {t('admin.templates.vtDynamicTrip')}
                  </CustomMenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 6 }}>
              <FormControl fullWidth>
                <InputLabel>
                  {t('admin.companyConfig.businessDaysRule')}
                </InputLabel>
                <Select
                  value={formData.business_days_rule}
                  label={t('admin.companyConfig.businessDaysRule')}
                  disabled={!!selectedTemplate?.is_default}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      business_days_rule: e.target.value as BusinessDaysRule,
                    })
                  }
                >
                  <CustomMenuItem value="FIXED_30">
                    {t('admin.templates.ruleFixed30')}
                  </CustomMenuItem>
                  <CustomMenuItem value="WORKALENDAR">
                    {t('admin.templates.ruleWorkalendar')}
                  </CustomMenuItem>
                </Select>
              </FormControl>
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpenDialog(false)}>
            {selectedTemplate?.is_default
              ? t('common.close')
              : t('common.cancel')}
          </Button>
          {!selectedTemplate?.is_default && (
            <Button variant="contained" onClick={handleSubmit}>
              {t('common.save')}
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </PageContainer>
  )
}

export default MathTemplateManager
