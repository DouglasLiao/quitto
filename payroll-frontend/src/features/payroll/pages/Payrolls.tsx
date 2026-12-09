import { useCallback, useState } from 'react'
import { Box, Typography, Button, Card } from '@mui/material'
import { Add, Visibility } from '@mui/icons-material'
import { GenericTable, StatusChip } from 'src/shared/components/table'
import {
  PayrollFiltersComponent,
  type PayrollFilters,
} from 'src/shared/components/filters'
import {
  PayrollFormDialog,
  PayrollDetailDialog,
} from 'src/shared/components/dialogs'
import { PayrollStats } from 'src/shared/components/stats'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import type {
  Payroll,
  PayrollCreateData,
  PayrollDetail,
} from 'src/shared/types'
import { formatCurrency } from 'src/shared/utils/formatters'
import {
  getPayrolls,
  createPayroll,
  getPayrollDetail,
  closePayroll,
  markPayrollAsPaid,
  reopenPayroll,
  updatePayroll,
  downloadPayrollFile,
} from 'src/features/payroll/api/payrollApi'
import { getProviders } from 'src/features/providers/api/providerApi'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { useI18n } from 'src/i18n'

/**
 * Number of providers loaded for the form selector. Uses its own cache key
 * (`queryKeys.providers.full`) so it does not collide with Settings' 1000-item list.
 */
const PROVIDERS_PAGE_SIZE = 100

const Payrolls = () => {
  const { t } = useI18n()
  const [openForm, setOpenForm] = useState(false)
  const [openDetail, setOpenDetail] = useState(false)
  const [selectedPayroll, setSelectedPayroll] = useState<number | null>(null)
  const [editingPayroll, setEditingPayroll] = useState<PayrollDetail | null>(
    null
  )
  const [filters, setFilters] = useState<PayrollFilters>({
    status: 'all',
    reference_month: '',
  })

  const queryClient = useQueryClient()
  const toast = useToast()

  const {
    data: payrollsData,
    isLoading,
    page,
    rowsPerPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: queryKeys.payrolls.list(filters),
    queryFn: ({ page, pageSize }) =>
      getPayrolls({ ...filters, page, page_size: pageSize }),
  })

  const { data: providersData } = useQuery({
    queryKey: queryKeys.providers.full(PROVIDERS_PAGE_SIZE),
    queryFn: () => getProviders({ page_size: PROVIDERS_PAGE_SIZE }),
  })

  const { data: payrollDetail } = useQuery({
    queryKey: queryKeys.payrolls.detail(selectedPayroll),
    queryFn: () => getPayrollDetail(selectedPayroll!),
    enabled: !!selectedPayroll && openDetail,
  })

  /**
   * Invalidate payroll queries (list + detail) together (F-09).
   */
  const invalidatePayrolls = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: queryKeys.payrolls.all })
  }, [queryClient])

  /**
   * Shared options factory for payroll status transitions (F-09).
   */
  const statusMutationOptions = (
    mutationFn: (id: number) => Promise<PayrollDetail>,
    successMessage: string
  ) => ({
    mutationFn,
    onSuccess: () => {
      invalidatePayrolls()
      toast.success(successMessage)
    },
    onError: (error: unknown) => toast.error(extractApiError(error)),
  })

  const closeMutation = useMutation(
    statusMutationOptions(closePayroll, t('payroll.closedSuccess'))
  )
  const markPaidMutation = useMutation(
    statusMutationOptions(markPayrollAsPaid, t('payroll.paidSuccess'))
  )
  const reopenMutation = useMutation(
    statusMutationOptions(reopenPayroll, t('payroll.reopenedSuccess'))
  )

  const createMutation = useMutation({
    mutationFn: createPayroll,
    onSuccess: () => {
      invalidatePayrolls()
      setOpenForm(false)
      toast.success(t('payroll.createdSuccess'))
    },
    // extractApiError surfaces the backend envelope message (F-08).
    onError: (error) => toast.error(extractApiError(error)),
  })

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number
      data: Partial<PayrollCreateData>
    }) => updatePayroll(id, data),
    onSuccess: () => {
      invalidatePayrolls()
      setEditingPayroll(null)
      setOpenForm(false)
      toast.success(t('payroll.updatedSuccess'))
    },
    onError: (error) => toast.error(extractApiError(error)),
  })

  const handleFormSubmit = (data: PayrollCreateData) => {
    if (editingPayroll) {
      updateMutation.mutate({ id: editingPayroll.id, data })
    } else {
      createMutation.mutate(data)
    }
  }

  const handleEdit = (payroll: PayrollDetail) => {
    setEditingPayroll(payroll)
    setOpenDetail(false)
    setOpenForm(true)
  }

  const handleViewDetails = (payroll: Payroll) => {
    setSelectedPayroll(payroll.id)
    setOpenDetail(true)
  }

  const handleDownloadFile = async (id: number) => {
    try {
      await downloadPayrollFile(id)
      toast.success(t('payroll.downloadSuccess'))
    } catch {
      toast.error(t('payroll.downloadError'))
    }
  }

  // getPayrolls() already declares Promise<PaginatedResponse<Payroll>> (F-15).
  const rawList: Payroll[] = payrollsData?.results ?? []

  return (
    <PageContainer>
      <PageHeader
        title={t('payroll.title')}
        subtitle={t('payroll.subtitle')}
        actions={
          <Button
            variant="contained"
            startIcon={<Add />}
            onClick={() => setOpenForm(true)}
          >
            {t('payroll.newPayroll')}
          </Button>
        }
      />

      <PayrollStats />

      {/* Filters */}
      <PayrollFiltersComponent
        filters={filters}
        onFiltersChange={(newFilters) => {
          setFilters(newFilters)
          resetPage()
        }}
        providers={providersData?.results ?? []}
      />
      <Card sx={{ p: 2 }}>
        {/* Table */}
        <GenericTable<Payroll>
          data={rawList}
          loading={isLoading}
          keyExtractor={(p) => p.id}
          columns={[
            {
              id: 'provider',
              label: t('payroll.provider'),
              accessor: 'provider_name',
            },
            {
              id: 'month',
              label: t('payroll.month'),
              accessor: 'reference_month',
            },
            {
              id: 'status',
              label: t('common.status'),
              render: (p) => (
                <StatusChip
                  status={p.status as 'DRAFT' | 'CLOSED' | 'PAID'}
                  label={p.status_display}
                />
              ),
            },
            {
              id: 'base',
              label: t('payroll.base'),
              align: 'right',
              render: (p) => formatCurrency(p.base_value),
            },
            {
              id: 'earnings',
              label: t('payroll.earnings'),
              align: 'right',
              render: (p) => (
                <Box sx={{ color: 'success.main' }}>
                  +{formatCurrency(p.total_earnings)}
                </Box>
              ),
            },
            {
              id: 'discounts',
              label: t('payroll.discounts'),
              align: 'right',
              render: (p) => (
                <Box sx={{ color: 'error.main' }}>
                  -{formatCurrency(p.total_discounts)}
                </Box>
              ),
            },
            {
              id: 'net',
              label: t('payroll.net'),
              align: 'right',
              render: (p) => (
                <Typography fontWeight={700}>
                  {formatCurrency(p.net_value)}
                </Typography>
              ),
            },
            {
              id: 'actions',
              label: t('common.actions'),
              align: 'right',
              render: (p) => (
                <Button
                  size="small"
                  startIcon={<Visibility />}
                  onClick={() => handleViewDetails(p)}
                >
                  Ver
                </Button>
              ),
            },
          ]}
          totalCount={payrollsData?.count ?? rawList.length}
          page={page}
          rowsPerPage={rowsPerPage}
          onPageChange={handlePageChange}
          onRowsPerPageChange={handleRowsPerPageChange}
        />
      </Card>

      {/* Form Dialog */}
      <PayrollFormDialog
        open={openForm}
        onClose={() => {
          setOpenForm(false)
          setEditingPayroll(null)
        }}
        onSubmit={handleFormSubmit}
        providers={providersData?.results ?? []}
        isPending={createMutation.isPending || updateMutation.isPending}
        editingPayroll={editingPayroll}
      />

      {/* Detail Dialog */}
      <PayrollDetailDialog
        open={openDetail}
        onClose={() => setOpenDetail(false)}
        payrollDetail={payrollDetail}
        onEdit={handleEdit}
        onClosePayroll={(id) => closeMutation.mutate(id)}
        onMarkPaid={(id) => markPaidMutation.mutate(id)}
        onReopen={(id) => reopenMutation.mutate(id)}
        onDownloadFile={handleDownloadFile}
        isClosing={closeMutation.isPending}
        isMarkingPaid={markPaidMutation.isPending}
        isReopening={reopenMutation.isPending}
      />
    </PageContainer>
  )
}

export default Payrolls
