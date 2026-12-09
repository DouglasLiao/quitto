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
import { useI18n } from 'src/i18n'

const Providers = () => {
  const { t } = useI18n()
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
      toast.success(t('providers.createdSuccess'))
    },
    // extractApiError reads the unified backend envelope including field_errors (F-08).
    onError: (error) => toast.error(extractApiError(error)),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Provider> }) =>
      updateProvider(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      handleCloseDialog()
      toast.success(t('providers.updatedSuccess'))
    },
    onError: (error) => toast.error(extractApiError(error)),
  })

  const deleteMutation = useMutation({
    mutationFn: deleteProvider,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.providers.all })
      toast.success(t('providers.deletedSuccess'))
    },
    // Surface backend rejection errors to the user.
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
      title: t('providers.deleteTitle'),
      message: t('providers.deleteMessage'),
      confirmLabel: t('providers.deleteConfirm'),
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
        title={t('providers.title')}
        subtitle={t('providers.subtitle')}
        actions={
          <>
            <SearchField
              onSearch={(val) => {
                setSearchTerm(val)
                resetPage()
              }}
              placeholder={t('providers.searchPlaceholder')}
              ariaLabel={t('providers.searchAria')}
              width={300}
            />
            <Button
              variant="contained"
              startIcon={<Add />}
              onClick={handleOpenCreateDialog}
            >
              {t('providers.addButton')}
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
              { id: 'name', label: t('providers.colName'), accessor: 'name' },
              { id: 'role', label: t('providers.colRole'), accessor: 'role' },
              {
                id: 'salary',
                label: t('providers.colSalary'),
                render: (p) => `R$ ${p.monthly_value || '0.00'}`,
              },
              {
                id: 'method',
                label: t('providers.colPaymentMethod'),
                accessor: 'payment_method',
              },
              {
                id: 'vt',
                label: t('providers.colVtTrips'),
                render: (p) => (p.vt_enabled ? `${p.vt_trips_per_day}` : '-'),
              },
              {
                id: 'actions',
                label: t('common.actions'),
                align: 'right',
                render: (p) => (
                  <>
                    <IconButton
                      size="small"
                      aria-label={t('providers.editAria', { name: p.name })}
                      onClick={() => handleEdit(p)}
                    >
                      <Edit />
                    </IconButton>
                    <IconButton
                      size="small"
                      color="error"
                      aria-label={t('providers.deleteAria', { name: p.name })}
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
