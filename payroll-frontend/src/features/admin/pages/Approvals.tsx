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
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { useI18n } from 'src/i18n'

const Approvals = () => {
  const toast = useToast()
  const { t } = useI18n()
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
    queryKey: queryKeys.companies.pending(search),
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
      toast.success(t('admin.approvals.approvedSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.companies.all })
      queryClient.invalidateQueries({ queryKey: queryKeys.superAdmin.all })
    },
    onError: (error) => {
      toast.error(extractApiError(error, t('admin.approvals.approveError')))
    },
  })

  const handleApprove = async (id: number) => {
    const ok = await confirm({
      title: t('admin.approvals.approveTitle'),
      message: t('admin.approvals.approveMessage'),
      confirmLabel: t('admin.approvals.approveConfirm'),
      severity: 'info',
    })
    if (ok) approveMutation.mutate(id)
  }

  const rejectMutation = useMutation({
    mutationFn: rejectCompany,
    onSuccess: () => {
      toast.success(t('admin.approvals.rejectedSuccess'))
      queryClient.invalidateQueries({ queryKey: queryKeys.companies.all })
      queryClient.invalidateQueries({ queryKey: queryKeys.superAdmin.all })
    },
    onError: (error) => {
      toast.error(extractApiError(error, t('admin.approvals.rejectError')))
    },
  })

  const handleReject = async (id: number) => {
    const ok = await confirm({
      title: t('admin.approvals.rejectTitle'),
      message: t('admin.approvals.rejectMessage'),
      confirmLabel: t('admin.approvals.rejectConfirm'),
      severity: 'error',
    })
    if (ok) rejectMutation.mutate(id)
  }

  return (
    <PageContainer>
      {confirmDialog}
      <PageHeader
        title={t('admin.approvals.title')}
        subtitle={t('admin.approvals.subtitle')}
        actions={
          <SearchField
            onSearch={(value) => {
              setSearch(value)
              resetPage()
            }}
            placeholder={t('admin.approvals.searchPlaceholder')}
            ariaLabel={t('admin.approvals.searchAria')}
            width={300}
          />
        }
      />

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
            label: t('admin.approvals.colCompany'),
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
            label: t('admin.approvals.colPhone'),
            render: (company) => company.phone || '-',
          },
          {
            id: 'created_at',
            label: t('admin.approvals.colCreatedAt'),
            render: (company) =>
              new Date(company.created_at).toLocaleDateString('pt-BR'),
          },
          {
            id: 'actions',
            label: t('common.actions'),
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
    </PageContainer>
  )
}

export default Approvals
