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

const Settings = () => {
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
   * Tarifa de VT: valor do servidor, sobreposto pela edição do usuário.
   *
   * Antes isto era um useEffect que chamava setVtFare dentro de um
   * `setTimeout(..., 0)` — e o comentário no código admitia que o timeout
   * existia só para silenciar o aviso de setState síncrono do React (F-12).
   * O workaround também tinha uma corrida: o guard `hasInitializedRef` era
   * marcado DENTRO do timeout, então duas respostas em sequência agendavam
   * dois timeouts antes de ele valer.
   *
   * Derivar durante o render elimina o efeito, o ref e o timeout: o estado
   * local guarda apenas a edição (null = "ainda não editado").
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
      // Devolve a autoridade ao servidor: a partir daqui o campo mostra o que
      // foi realmente persistido, e não a última tecla digitada.
      setEditedVtFare(null)
      toast.success(`Tarifa atualizada para ${result.updated} colaborador(es)!`)
      setConfirmDialogOpen(false)
    },
    onError: (error) => {
      toast.error(`Erro ao atualizar tarifa: ${extractApiError(error)}`)
    },
  })

  const handleConfirmUpdate = () => {
    bulkMutation.mutate(vtFare)
  }

  if (isLoading) {
    return <LoadingState label="Carregando configurações" />
  }

  const providersWithVT =
    providersData?.results?.filter((p) => p.vt_enabled) || []

  return (
    <PageContainer maxWidth="lg">
      <PageHeader
        title="Configurações"
        subtitle="Parâmetros aplicados ao cálculo das folhas"
      />

      {/* VT Configuration Section */}
      <Card sx={{ p: 3, mb: 3 }}>
        <Box sx={{ mb: 3 }}>
          <Typography
            variant="h6"
            sx={{ display: 'flex', alignItems: 'center', gap: 1 }}
          >
            Vale Transporte
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Configure a tarifa do vale transporte para todos os colaboradores
          </Typography>
        </Box>

        <Alert severity="info" icon={<InfoIcon />} sx={{ mb: 3 }}>
          <Typography variant="body2">
            <strong>Atenção:</strong> Esta ação atualizará a tarifa de VT para
            TODOS os {providersWithVT.length} colaboradores que recebem Vale
            Transporte.
          </Typography>
        </Alert>

        <Grid container spacing={3}>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField
              label="Tarifa da Passagem (R$)"
              value={vtFare}
              onChange={(e) => setEditedVtFare(e.target.value)}
              fullWidth
              placeholder="4.60"
              helperText={`Será aplicado a ${providersWithVT.length} colaborador(es) com VT`}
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
                Exemplo de cálculo mensal:
              </Typography>
              <Typography variant="h6" color="primary.main">
                4 viagens x R$ {vtFare} x 22 dias = R${' '}
                {(4 * parseFloat(vtFare || '0') * 22).toFixed(2)}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                (2 ônibus, ida e volta, mês completo)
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
            Atualizar Tarifa para Todos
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
            Confirmar Atualização em Massa
          </Box>
        </DialogTitle>
        <DialogContent>
          <Alert severity="warning" sx={{ mb: 2 }}>
            Você está prestes a atualizar a tarifa de VT para{' '}
            <strong>{affectedProviders.length} colaboradores</strong>.
          </Alert>
          <Typography variant="body2">
            Colaboradores que serão afetados:
          </Typography>
          <Box sx={{ mt: 1, maxHeight: 200, overflow: 'auto' }}>
            <ul>
              {affectedProviders.map((p) => (
                <li key={p.id}>
                  <Typography variant="body2">
                    {p.name} - Atual: R$ {p.vt_fare} → Novo: R$ {vtFare}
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
            Cancelar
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
            Confirmar Atualização
          </Button>
        </DialogActions>
      </Dialog>

      {/* Future Features Section */}
      <Card sx={{ p: 3 }}>
        <Typography variant="h6" sx={{ mb: 2 }}>
          Recursos Futuros
        </Typography>
        <Alert severity="info" sx={{ mb: 2 }}>
          <Typography variant="body2">
            <strong>Web Scraping Automático:</strong> Em desenvolvimento
          </Typography>
          <Typography variant="caption" display="block" sx={{ mt: 1 }}>
            Futuramente, o sistema buscará automaticamente o valor atualizado da
            tarifa diretamente dos sites oficiais de transporte público.
          </Typography>
        </Alert>

        <Typography variant="body2" color="text.secondary">
          Outras melhorias planejadas:
        </Typography>
        <ul style={{ margin: '8px 0', paddingLeft: '20px' }}>
          <li>
            <Typography variant="body2" color="text.secondary">
              Atualização automática de tarifas por região
            </Typography>
          </li>
          <li>
            <Typography variant="body2" color="text.secondary">
              Histórico de alterações de tarifas
            </Typography>
          </li>
          <li>
            <Typography variant="body2" color="text.secondary">
              Notificações quando houver mudança de tarifa
            </Typography>
          </li>
        </ul>
      </Card>
    </PageContainer>
  )
}

export default Settings
