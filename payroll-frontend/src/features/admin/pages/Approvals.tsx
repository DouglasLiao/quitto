import { Box, Typography, Button } from '@mui/material'
import { useState } from 'react'
import {
  CheckCircle as CheckIcon,
  Cancel as CancelIcon,
} from '@mui/icons-material'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import {
  getCompanies,
  approveCompany,
  rejectCompany,
} from 'src/features/admin/api/superAdminApi'
import { SearchField } from 'src/shared/components/search'
import { GenericTable } from 'src/shared/components/table'
import { useConfirmDialog } from 'src/shared/hooks/useConfirmDialog'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'

const Approvals = () => {
  const toast = useToast()
  const queryClient = useQueryClient()
  const { confirm, confirmDialog } = useConfirmDialog()
  const [search, setSearch] = useState('')

  const {
    data,
    isLoading,
    page,
    rowsPerPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: ['pendingCompanies', search],
    queryFn: ({ page, pageSize }) =>
      getCompanies({
        is_active: false,
        page,
        page_size: pageSize,
        search,
      }),
  })

  const pendingCompanies = data?.results || []

  const approveMutation = useMutation({
    mutationFn: approveCompany,
    onSuccess: () => {
      toast.success('Empresa aprovada com sucesso!')
      queryClient.invalidateQueries({ queryKey: ['pendingCompanies'] })
      queryClient.invalidateQueries({ queryKey: ['companies'] })
      queryClient.invalidateQueries({ queryKey: ['superAdminStats'] })
    },
    onError: () => {
      toast.error('Erro ao aprovar empresa.')
    },
  })

  const handleApprove = async (id: number) => {
    const ok = await confirm({
      title: 'Aprovar empresa',
      message: 'Deseja aprovar esta empresa e ativar sua assinatura?',
      confirmLabel: 'Aprovar',
      severity: 'info',
    })
    if (ok) approveMutation.mutate(id)
  }

  const rejectMutation = useMutation({
    mutationFn: rejectCompany,
    onSuccess: () => {
      toast.success('Empresa rejeitada com sucesso!')
      queryClient.invalidateQueries({ queryKey: ['pendingCompanies'] })
      queryClient.invalidateQueries({ queryKey: ['companies'] })
      queryClient.invalidateQueries({ queryKey: ['superAdminStats'] })
    },
    onError: () => {
      toast.error('Erro ao rejeitar empresa.')
    },
  })

  const handleReject = async (id: number) => {
    const ok = await confirm({
      title: 'Rejeitar empresa',
      message:
        'Tem certeza que deseja REJEITAR esta empresa? Os dados serão excluídos permanentemente.',
      confirmLabel: 'Rejeitar',
      severity: 'error',
    })
    if (ok) rejectMutation.mutate(id)
  }

  return (
    <Box>
      {confirmDialog}
      <Box
        sx={{
          mb: 4,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <Box>
          <Typography variant="h4" fontWeight="bold">
            Aprovações Pendentes
          </Typography>
          <Typography color="textSecondary">
            Empresas que se cadastraram e aguardam liberação.
          </Typography>
        </Box>
        <SearchField
          onSearch={(value) => {
            setSearch(value)
            resetPage()
          }}
          placeholder="Buscar empresa..."
          width={300}
        />
      </Box>

      <GenericTable
        data={pendingCompanies}
        loading={isLoading}
        keyExtractor={(company) => company.id}
        totalCount={data?.count || 0}
        page={page}
        rowsPerPage={rowsPerPage}
        onPageChange={handlePageChange}
        onRowsPerPageChange={handleRowsPerPageChange}
        columns={[
          {
            id: 'name',
            label: 'Empresa',
            render: (company) => (
              <Box>
                <Typography variant="subtitle2">{company.name}</Typography>
                <Typography variant="caption" color="textSecondary">
                  {company.email}
                </Typography>
              </Box>
            ),
          },
          { id: 'cnpj', label: 'CNPJ', accessor: 'cnpj' },
          {
            id: 'phone',
            label: 'Telefone',
            render: (company) => company.phone || '-',
          },
          {
            id: 'created_at',
            label: 'Data Cadastro',
            render: (company) =>
              new Date(company.created_at).toLocaleDateString('pt-BR'),
          },
          {
            id: 'actions',
            label: 'Ações',
            align: 'right',
            render: (company) => (
              <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button
                  variant="outlined"
                  color="error"
                  size="small"
                  startIcon={<CancelIcon />}
                  onClick={() => handleReject(company.id)}
                  disabled={
                    rejectMutation.isPending || approveMutation.isPending
                  }
                  sx={{ mr: 1 }}
                >
                  Rejeitar
                </Button>
                <Button
                  variant="contained"
                  color="success"
                  size="small"
                  startIcon={<CheckIcon />}
                  onClick={() => handleApprove(company.id)}
                  disabled={approveMutation.isPending}
                >
                  Aprovar
                </Button>
              </Box>
            ),
          },
        ]}
      />
    </Box>
  )
}

export default Approvals
