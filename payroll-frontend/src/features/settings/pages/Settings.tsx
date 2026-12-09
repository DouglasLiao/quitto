import { useState } from 'react'
import {
  Box,
  Typography,
  Button,
  Card,
  TextField,
  Alert,
  Paper,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  CircularProgress,
} from '@mui/material'
import {
  Save,
  Info as InfoIcon,
  Warning as WarningIcon,
} from '@mui/icons-material'
import Grid from '@mui/material/Grid'
import { useToast } from 'src/shared/hooks/useToast'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getProviders,
  bulkUpdateVTFare,
} from 'src/features/providers/api/providerApi'
import { extractApiError } from 'src/shared/api/apiError'
import type { Provider } from 'src/shared/types'
import { queryKeys } from 'src/shared/api/queryKeys'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { LoadingState } from 'src/shared/components/feedback'
import { useI18n } from 'src/i18n'

const Settings = () => {
  const { t } = useI18n()
  const toast = useToast()
  const queryClient = useQueryClient()
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false)
  const [affectedProviders, setAffectedProviders] = useState<Provider[]>([])

  // Fetch all providers to get current VT fare
  const { data: providersData, isLoading } = useQuery({
    queryKey: queryKeys.providers.full(1000),
    queryFn: () => getProviders({ page: 1, page_size: 1000 }),
  })

  /**
   * Transport voucher fare: server value overridden by user edit.
   * Deriving during render avoids effect/timeout races; local state stores
   * only the user's unsaved edit (null = not edited yet) (F-12).
   */
  const [editedVtFare, setEditedVtFare] = useState<string | null>(null)
  const serverVtFare = providersData?.results?.find(
    (p) => p.vt_enabled && p.vt_fare
  )?.vt_fare
  const vtFare = editedVtFare ?? serverVtFare ?? '4.60'

  const handleSaveClick = () => {
    if (!providersData?.results) return

    // Find all providers with VT enabled
    const affected = providersData.results.filter((p) => p.vt_enabled)
    setAffectedProviders(affected)
    setConfirmDialogOpen(true)
  }

  const bulkMutation = useMutation({
    mutationFn: (fare: string) => bulkUpdateVTFare(fare),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      // Hand authority back to the server so the input reflects the persisted value.
      setEditedVtFare(null)
      toast.success(t('settings.vt.updatedSuccess', { count: result.updated }))
      setConfirmDialogOpen(false)
    },
    onError: (error) => {
      toast.error(
        t('settings.vt.updateError', { error: extractApiError(error) })
      )
    },
  })

  const handleConfirmUpdate = () => {
    bulkMutation.mutate(vtFare)
  }

  if (isLoading) {
    return <LoadingState label={t('settings.loading')} />
  }

  const providersWithVT =
    providersData?.results?.filter((p) => p.vt_enabled) || []

  return (
    <PageContainer maxWidth="lg">
      <PageHeader
        title={t('settings.title')}
        subtitle={t('settings.subtitle')}
      />

      {/* VT Configuration Section */}
      <Card sx={{ p: 3, mb: 3 }}>
        <Box sx={{ mb: 3 }}>
          <Typography
            variant="h6"
            sx={{ display: 'flex', alignItems: 'center', gap: 1 }}
          >
            {t('settings.vt.title')}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {t('settings.vt.subtitle')}
          </Typography>
        </Box>

        <Alert severity="info" icon={<InfoIcon />} sx={{ mb: 3 }}>
          <Typography variant="body2">
            <strong>{t('settings.vt.warningPrefix')}</strong>{' '}
            {t('settings.vt.warningBody', { count: providersWithVT.length })}
          </Typography>
        </Alert>

        <Grid container spacing={3}>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label={t('settings.vt.fareLabel')}
              value={vtFare}
              onChange={(e) => setEditedVtFare(e.target.value)}
              fullWidth
              placeholder="4.60"
              helperText={t('settings.vt.fareHelper', {
                count: providersWithVT.length,
              })}
              type="number"
              slotProps={{ htmlInput: { step: '0.01', min: '0' } }}
            />
          </Grid>

          <Grid size={{ xs: 12, md: 6 }}>
            <Paper
              sx={{
                p: 2,
                bgcolor: 'primary.50',
                border: '1px solid',
                borderColor: 'primary.200',
              }}
            >
              <Typography
                variant="caption"
                color="text.secondary"
                display="block"
              >
                {t('settings.vt.exampleTitle')}
              </Typography>
              <Typography variant="h6" color="primary.main">
                {t('settings.vt.exampleFormula', {
                  fare: vtFare,
                  total: (4 * parseFloat(vtFare || '0') * 22).toFixed(2),
                })}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {t('settings.vt.exampleNote')}
              </Typography>
            </Paper>
          </Grid>
        </Grid>

        <Box sx={{ mt: 3, display: 'flex', justifyContent: 'flex-end' }}>
          <Button
            variant="contained"
            startIcon={<Save />}
            onClick={handleSaveClick}
            disabled={providersWithVT.length === 0}
          >
            {t('settings.vt.updateAll')}
          </Button>
        </Box>
      </Card>

      {/* Confirmation Dialog */}
      <Dialog
        open={confirmDialogOpen}
        onClose={() => setConfirmDialogOpen(false)}
        aria-labelledby="vt-confirm-dialog-title"
      >
        <DialogTitle id="vt-confirm-dialog-title">
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <WarningIcon color="warning" />
            {t('settings.vt.dialogTitle')}
          </Box>
        </DialogTitle>
        <DialogContent>
          <Alert severity="warning" sx={{ mb: 2 }}>
            {t('settings.vt.dialogWarning', {
              count: affectedProviders.length,
            })}
          </Alert>
          <Typography variant="body2">
            {t('settings.vt.affectedLabel')}
          </Typography>
          <Box sx={{ mt: 1, maxHeight: 200, overflow: 'auto' }}>
            <ul>
              {affectedProviders.map((p) => (
                <li key={p.id}>
                  <Typography variant="body2">
                    {t('settings.vt.affectedItem', {
                      name: p.name,
                      current: p.vt_fare ?? '',
                      next: vtFare,
                    })}
                  </Typography>
                </li>
              ))}
            </ul>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => setConfirmDialogOpen(false)}
            disabled={bulkMutation.isPending}
          >
            {t('common.cancel')}
          </Button>
          <Button
            variant="contained"
            onClick={handleConfirmUpdate}
            color="primary"
            disabled={bulkMutation.isPending}
            startIcon={
              bulkMutation.isPending ? (
                <CircularProgress size={16} color="inherit" />
              ) : undefined
            }
          >
            {t('settings.vt.confirmUpdate')}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Future Features Section */}
      <Card sx={{ p: 3 }}>
        <Typography variant="h6" sx={{ mb: 2 }}>
          {t('settings.future.title')}
        </Typography>
        <Alert severity="info" sx={{ mb: 2 }}>
          <Typography variant="body2">
            <strong>{t('settings.future.scrapingTitle')}</strong>{' '}
            {t('settings.future.inDev')}
          </Typography>
          <Typography variant="caption" display="block" sx={{ mt: 1 }}>
            {t('settings.future.scrapingDesc')}
          </Typography>
        </Alert>

        <Typography variant="body2" color="text.secondary">
          {t('settings.future.planned')}
        </Typography>
        <ul style={{ margin: '8px 0', paddingLeft: '20px' }}>
          <li>
            <Typography variant="body2" color="text.secondary">
              {t('settings.future.item1')}
            </Typography>
          </li>
          <li>
            <Typography variant="body2" color="text.secondary">
              {t('settings.future.item2')}
            </Typography>
          </li>
          <li>
            <Typography variant="body2" color="text.secondary">
              {t('settings.future.item3')}
            </Typography>
          </li>
        </ul>
      </Card>
    </PageContainer>
  )
}

export default Settings
