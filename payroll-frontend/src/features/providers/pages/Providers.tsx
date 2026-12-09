import { useState } from 'react'
import { Button, IconButton, Card } from '@mui/material'
import { Add, Edit, Delete } from '@mui/icons-material'
import { GenericTable, type Column } from 'src/shared/components/table'
import { SearchField } from 'src/shared/components/search'
import { ProviderDialog } from 'src/shared/components/dialogs/ProviderDialog'
import type { ProviderFormInputs } from 'src/shared/components/dialogs/ProviderDialog'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import { useConfirmDialog } from 'src/shared/hooks/useConfirmDialog'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import {
  getProviders,
  createProvider,
  deleteProvider,
  updateProvider,
} from 'src/features/providers/api/providerApi'
import type { Provider } from 'src/shared/types'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'

const Providers = () => {
  const [open, setOpen] = useState(false)
  const [editingProvider, setEditingProvider] = useState<Provider | null>(null)
  const [searchTerm, setSearchTerm] = useState('')

  const queryClient = useQueryClient()
  const toast = useToast()
  const { confirm, confirmDialog } = useConfirmDialog()

  const {
    data: providersData,
    isLoading,
    page,
    rowsPerPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: queryKeys.providers.list(searchTerm),
    queryFn: ({ page, pageSize }) =>
      getProviders({
        page,
        page_size: pageSize,
        search: searchTerm,
      }),
  })

  const createMutation = useMutation({
    mutationFn: createProvider,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      handleCloseDialog()
      toast.success('Colaborador criado com sucesso')
    },
    // extractApiError lê o envelope unificado do backend; o encadeamento
    // manual de fallbacks que existia aqui não cobria `error.field_errors`
    // e perdia a mensagem real em erros de validação (F-08).
    onError: (error) => toast.error(extractApiError(error)),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Provider> }) =>
      updateProvider(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      handleCloseDialog()
      toast.success('Colaborador atualizado com sucesso')
    },
    onError: (error) => toast.error(extractApiError(error)),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteProvider,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      toast.success('Colaborador removido')
    },
    // Antes não havia onError: uma remoção recusada pelo backend falhava em
    // silêncio e o usuário via a linha continuar na tabela sem explicação.
    onError: (error) => toast.error(extractApiError(error)),
  })

  const handleSubmit = (data: ProviderFormInputs) => {
    if (editingProvider) {
      updateMutation.mutate({
        id: editingProvider.id,
        data: data as unknown as Partial<Provider>,
      })
    } else {
      createMutation.mutate(data as unknown as Omit<Provider, 'id'>)
    }
  }

  const handleDelete = async (id: number) => {
    const ok = await confirm({
      title: 'Remover colaborador',
      message: 'Tem certeza que deseja remover este colaborador?',
      confirmLabel: 'Remover',
      severity: 'error',
    })
    if (ok) deleteMutation.mutate(id)
  }

  const handleEdit = (provider: Provider) => {
    setEditingProvider(provider)
    setOpen(true)
  }

  const handleCloseDialog = () => {
    setOpen(false)
    setEditingProvider(null)
  }

  const handleOpenCreateDialog = () => {
    setEditingProvider(null)
    setOpen(true)
  }

  const rawList: Provider[] =
    providersData?.results ??
    (Array.isArray(providersData) ? providersData : [])

  const listCount = providersData?.count ?? rawList.length

  const isSubmitting = createMutation.isPending || updateMutation.isPending

  return (
    <PageContainer>
      {confirmDialog}
      <PageHeader
        title="Colaboradores"
        subtitle="Cadastro dos prestadores e seus dados de pagamento"
        actions={
          <>
            <SearchField
              onSearch={(val) => {
                setSearchTerm(val)
                resetPage()
              }}
              placeholder="Buscar por nome ou cargo..."
              ariaLabel="Buscar colaborador por nome ou cargo"
              width={300}
            />
            <Button
              variant="contained"
              startIcon={<Add />}
              onClick={handleOpenCreateDialog}
            >
              Adicionar Colaborador
            </Button>
          </>
        }
      />

      <Card sx={{ p: 2 }}>
        <GenericTable<Provider>
          data={rawList}
          loading={isLoading}
          keyExtractor={(p) => p.id}
          totalCount={listCount}
          page={page}
          rowsPerPage={rowsPerPage}
          onPageChange={handlePageChange}
          onRowsPerPageChange={handleRowsPerPageChange}
          columns={
            [
              { id: 'name', label: 'Nome', accessor: 'name' },
              { id: 'role', label: 'Cargo', accessor: 'role' },
              {
                id: 'salary',
                label: 'Salário Base',
                render: (p) => `R$ ${p.monthly_value || '0.00'}`,
              },
              {
                id: 'method',
                label: 'Forma de Pagamento',
                accessor: 'payment_method',
              },
              {
                id: 'vt',
                label: 'Número de vales por dia',
                render: (p) => (p.vt_enabled ? `${p.vt_trips_per_day}` : '-'),
              },
              {
                id: 'actions',
                label: 'Ações',
                align: 'right',
                render: (p) => (
                  <>
                    <IconButton
                      size="small"
                      aria-label={`Editar ${p.name}`}
                      onClick={() => handleEdit(p)}
                    >
                      <Edit />
                    </IconButton>
                    <IconButton
                      size="small"
                      color="error"
                      aria-label={`Excluir ${p.name}`}
                      onClick={() => handleDelete(p.id)}
                    >
                      <Delete />
                    </IconButton>
                  </>
                ),
              },
            ] as Column<Provider>[]
          }
        />
      </Card>

      <ProviderDialog
        open={open}
        provider={editingProvider}
        onClose={handleCloseDialog}
        onSubmit={handleSubmit}
        isSubmitting={isSubmitting}
      />
    </PageContainer>
  )
}

export default Providers
