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
import { useI18n } from 'src/i18n'

export default function Companies() {
  const { t } = useI18n()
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
      toast.success(t('admin.companies.deletedSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.companies.all })
    },
    onError: (error: unknown) => {
      toast.error(extractApiError(error, t('admin.companies.deleteError')))
    },
  })

  const handleDeleteCompany = async (id: number) => {
    const ok = await confirm({
      title: t('admin.companies.deleteTitle'),
      message: t('admin.companies.deleteMessage'),
      confirmLabel: t('common.delete'),
      severity: 'error',
    })
    if (ok) deleteCompanyMutation.mutate(id)
  }

  const columns: Column<Company>[] = [
    {
      id: 'name',
      label: t('admin.approvals.colCompany'),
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
      label: t('admin.companies.colStartDate'),
      render: (company) => new Date(company.created_at).toLocaleDateString(),
    },
    {
      id: 'license',
      label: t('admin.companies.colLicense'),
      render: (company) =>
        company.subscription_end_date
          ? new Date(company.subscription_end_date).toLocaleDateString()
          : '-',
    },
    {
      id: 'edit',
      label: t('admin.companies.colEdit'),
      align: 'center',
      render: (company) => (
        <IconButton
          aria-label={t('admin.companies.settingsAria', {
            name: company.name,
          })}
          size="small"
          color="primary"
          title={t('layout.sidebar.configs')}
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
      label: t('admin.companies.colDelete'),
      align: 'right',
      render: (company) => (
        <IconButton
          size="small"
          color="error"
          aria-label={t('admin.companies.deleteAria', { name: company.name })}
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
        title={t('admin.companies.title')}
        subtitle={t('admin.companies.subtitle')}
        actions={
          <SearchField
            onSearch={(value) => {
              setSearch(value)
              resetPage()
            }}
            placeholder={t('admin.companies.searchPlaceholder')}
            ariaLabel={t('admin.companies.searchAria')}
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
        emptyMessage={t('admin.companies.empty')}
      />
    </PageContainer>
  )
}
