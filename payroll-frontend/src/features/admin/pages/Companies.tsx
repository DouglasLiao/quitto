import { useState } from 'react'
import { Box, Typography, IconButton } from '@mui/material'
import { useNavigate } from 'react-router-dom'
import {
  Delete as DeleteIcon,
  Business as BusinessIcon,
  Settings as SettingsIcon,
} from '@mui/icons-material'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  getCompanies,
  deleteCompany,
} from 'src/features/admin/api/superAdminApi'
import { GenericTable, type Column } from 'src/shared/components/table'
import { SearchField } from 'src/shared/components/search'
import { useConfirmDialog } from 'src/shared/hooks/useConfirmDialog'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import { useToast } from 'src/shared/hooks/useToast'
import { extractApiError } from 'src/shared/api/apiError'
import type { Company } from 'src/shared/types'
import { queryKeys } from 'src/shared/api/queryKeys'
import { PageContainer, PageHeader } from 'src/shared/components/layout'

export default function Companies() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const toast = useToast()
  const { confirm, confirmDialog } = useConfirmDialog()
  const [search, setSearch] = useState('')

  // Fetch companies
  const {
    data,
    isLoading,
    page,
    rowsPerPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: queryKeys.companies.list(search),
    queryFn: ({ page, pageSize }) =>
      getCompanies({ page, page_size: pageSize, search }),
  })

  const companies = data?.results || []

  const deleteCompanyMutation = useMutation({
    mutationFn: deleteCompany,
    onSuccess: () => {
      toast.success('Empresa deletada com sucesso!')
      queryClient.invalidateQueries({ queryKey: queryKeys.companies.all })
    },
    onError: (error: unknown) => {
      toast.error(extractApiError(error, 'Erro ao deletar empresa'))
    },
  })

  const handleDeleteCompany = async (id: number) => {
    const ok = await confirm({
      title: 'Deletar empresa',
      message: 'Tem certeza que deseja deletar esta empresa?',
      confirmLabel: 'Deletar',
      severity: 'error',
    })
    if (ok) deleteCompanyMutation.mutate(id)
  }

  const columns: Column<Company>[] = [
    {
      id: 'name',
      label: 'Empresa',
      render: (company) => (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <BusinessIcon color="primary" />
          <Typography variant="body2" fontWeight={500}>
            {company.name}
          </Typography>
        </Box>
      ),
    },
    {
      id: 'cnpj',
      label: 'CNPJ',
      accessor: 'cnpj',
    },
    {
      id: 'start_date',
      label: 'Data de Início',
      render: (company) => new Date(company.created_at).toLocaleDateString(),
    },
    {
      id: 'license',
      label: 'Licença',
      render: (company) =>
        company.subscription_end_date
          ? new Date(company.subscription_end_date).toLocaleDateString()
          : '-',
    },
    {
      id: 'edit',
      label: 'Editar',
      align: 'center',
      render: (company) => (
        <IconButton
          aria-label={`Configurações de ${company.name}`}
          size="small"
          color="primary"
          title="Configurações"
          onClick={() =>
            navigate(`/super-admin/companies/${company.id}/config`)
          }
        >
          <SettingsIcon fontSize="small" />
        </IconButton>
      ),
    },
    {
      id: 'actions',
      label: 'Deleção',
      align: 'right',
      render: (company) => (
        <IconButton
          size="small"
          color="error"
          aria-label={`Excluir empresa ${company.name}`}
          onClick={() => handleDeleteCompany(company.id)}
          disabled={company.id === 1}
        >
          <DeleteIcon />
        </IconButton>
      ),
    },
  ]

  return (
    <PageContainer>
      {confirmDialog}
      <PageHeader
        title="Empresas"
        subtitle="Cadastro e configuração das empresas da plataforma"
        actions={
          <SearchField
            onSearch={(value) => {
              setSearch(value)
              resetPage()
            }}
            placeholder="Buscar por nome ou CNPJ..."
            ariaLabel="Buscar empresas por nome ou CNPJ"
            width={300}
          />
        }
      />

      <GenericTable
        data={companies}
        columns={columns}
        keyExtractor={(item) => item.id}
        loading={isLoading}
        totalCount={data?.count || 0}
        page={page}
        rowsPerPage={rowsPerPage}
        onPageChange={handlePageChange}
        onRowsPerPageChange={handleRowsPerPageChange}
        rowsPerPageOptions={[10, 25, 50, 100]}
        emptyMessage="Nenhuma empresa cadastrada"
      />
    </PageContainer>
  )
}
