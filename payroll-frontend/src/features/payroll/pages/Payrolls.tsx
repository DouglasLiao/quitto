import { useState } from 'react'
import { Box, Typography, Button, Container, Card } from '@mui/material'
import { Add, Visibility } from '@mui/icons-material'
import { GenericTable } from 'src/shared/components/table'
import { StatusChip } from 'src/shared/components/table'
import {
  PayrollFiltersComponent,
  type PayrollFilters,
} from 'src/shared/components/filters'
import { PayrollFormDialog } from 'src/shared/components/dialogs'
import { PayrollDetailDialog } from 'src/shared/components/dialogs'
import { PayrollStats } from 'src/shared/components/stats'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useToast } from 'src/shared/hooks/useToast'
import type {
  Payroll,
  PayrollCreateData,
  PayrollDetail,
  PaginatedResponse,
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

const Payrolls = () => {
  const [openForm, setOpenForm] = useState(false)
  const [openDetail, setOpenDetail] = useState(false)
  const [selectedPayroll, setSelectedPayroll] = useState<number | null>(null)
  const [editingPayroll, setEditingPayroll] = useState<PayrollDetail | null>(
    null
  )
  const [page, setPage] = useState(0)
  const [rowsPerPage, setRowsPerPage] = useState(10)
  const [filters, setFilters] = useState<PayrollFilters>({
    status: 'all',
    reference_month: '',
  })

  const queryClient = useQueryClient()
  const toast = useToast()

  const { data: payrollsData, isLoading } = useQuery({
    queryKey: ['payrolls', filters, page, rowsPerPage],
    queryFn: () =>
      getPayrolls({ ...filters, page: page + 1, page_size: rowsPerPage }),
  })

  const { data: providersData } = useQuery({
    queryKey: ['providers'],
    queryFn: () => getProviders({ page_size: 100 }),
  })

  const { data: payrollDetail } = useQuery({
    queryKey: ['payroll-detail', selectedPayroll],
    queryFn: () => getPayrollDetail(selectedPayroll!),
    enabled: !!selectedPayroll && openDetail,
  })

  const createMutation = useMutation({
    mutationFn: createPayroll,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['payrolls'] })
      setOpenForm(false)
      toast.success('Folha criada com sucesso!')
    },
    onError: (error: Error) => toast.error(error.message),
  })

  const closeMutation = useMutation({
    mutationFn: closePayroll,
    onSuccess: (updatedPayroll) => {
      // Manual cache update for list
      queryClient.setQueryData(
        ['payrolls', filters, page, rowsPerPage],
        (old: PaginatedResponse<Payroll> | undefined) => {
          if (!old) return old
          return {
            ...old,
            results: old.results.map((p) =>
              p.id === updatedPayroll.id
                ? { ...p, status: 'CLOSED', status_display: 'Fechada' }
                : p
            ),
          }
        }
      )

      // Manual cache update for detail
      queryClient.setQueryData(
        ['payroll-detail', selectedPayroll],
        (old: PayrollDetail | undefined) => {
          if (!old || old.id !== updatedPayroll.id) return old
          return { ...old, status: 'CLOSED', status_display: 'Fechada' }
        }
      )

      queryClient.invalidateQueries({ queryKey: ['payrolls'] })
      queryClient.invalidateQueries({ queryKey: ['payroll-detail'] })
      toast.success('Folha fechada com sucesso!')
    },
  })

  const markPaidMutation = useMutation({
    mutationFn: markPayrollAsPaid,
    onSuccess: (updatedPayroll) => {
      // Manual cache update for list
      queryClient.setQueryData(
        ['payrolls', filters, page, rowsPerPage],
        (old: PaginatedResponse<Payroll> | undefined) => {
          if (!old) return old
          return {
            ...old,
            results: old.results.map((p) =>
              p.id === updatedPayroll.id
                ? { ...p, status: 'PAID', status_display: 'Paga' }
                : p
            ),
          }
        }
      )

      // Manual cache update for detail
      queryClient.setQueryData(
        ['payroll-detail', selectedPayroll],
        (old: PayrollDetail | undefined) => {
          if (!old || old.id !== updatedPayroll.id) return old
          return { ...old, status: 'PAID', status_display: 'Paga' }
        }
      )

      queryClient.invalidateQueries({ queryKey: ['payrolls'] })
      queryClient.invalidateQueries({ queryKey: ['payroll-detail'] })
      toast.success('Folha marcada como paga!')
    },
  })

  const reopenMutation = useMutation({
    mutationFn: reopenPayroll,
    onSuccess: (updatedPayroll) => {
      // Manual cache update for list
      queryClient.setQueryData(
        ['payrolls', filters, page, rowsPerPage],
        (old: PaginatedResponse<Payroll> | undefined) => {
          if (!old) return old
          return {
            ...old,
            results: old.results.map((p) =>
              p.id === updatedPayroll.id
                ? { ...p, status: 'DRAFT', status_display: 'Rascunho' }
                : p
            ),
          }
        }
      )

      // Manual cache update for detail
      queryClient.setQueryData(
        ['payroll-detail', selectedPayroll],
        (old: PayrollDetail | undefined) => {
          if (!old || old.id !== updatedPayroll.id) return old
          return { ...old, status: 'DRAFT', status_display: 'Rascunho' }
        }
      )

      queryClient.invalidateQueries({ queryKey: ['payrolls'] })
      queryClient.invalidateQueries({ queryKey: ['payroll-detail'] })
      toast.success('Folha reaberta com sucesso!')
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number
      data: Partial<PayrollCreateData>
    }) => updatePayroll(id, data),
    onSuccess: (updatedData) => {
      // Update payrolls list cache manually for immediate feedback
      queryClient.setQueryData(
        ['payrolls', filters, page, rowsPerPage],
        (old: PaginatedResponse<Payroll>) => {
          if (!old) return old
          return {
            ...old,
            results: old.results.map((p: Payroll) =>
              p.id === updatedData.id ? { ...p, ...updatedData } : p
            ),
          }
        }
      )

      // Invalidate both queries to ensure total sync with backend
      queryClient.invalidateQueries({ queryKey: ['payrolls'] })
      queryClient.invalidateQueries({ queryKey: ['payroll-detail'] })

      setEditingPayroll(null)
      setOpenForm(false)
      toast.success('Folha atualizada com sucesso!')
    },
    onError: (error: Error) => {
      toast.error(error.message)
    },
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

  const handlePageChange = (newPage: number) => {
    setPage(newPage)
  }

  const handleRowsPerPageChange = (newRowsPerPage: number) => {
    setRowsPerPage(newRowsPerPage)
    setPage(0)
  }

  const handleViewDetails = (payroll: Payroll) => {
    setSelectedPayroll(payroll.id)
    setOpenDetail(true)
  }

  const handleDownloadFile = async (id: number) => {
    try {
      await downloadPayrollFile(id)
      toast.success('Arquivo baixado com sucesso!')
    } catch {
      toast.error('Erro ao baixar arquivo')
    }
  }

  const rawList: Payroll[] =
    (payrollsData as any)?.results ||
    (Array.isArray(payrollsData) ? payrollsData : [])

  return (
    <Container maxWidth="xl" sx={{ py: 2 }}>
      {/* Header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Folhas de Pagamento</Typography>
        <Button
          variant="contained"
          startIcon={<Add />}
          onClick={() => setOpenForm(true)}
        >
          Nova Folha
        </Button>
      </Box>

      {/* Stats Cards */}
      <PayrollStats />

      {/* Filters */}
      <PayrollFiltersComponent
        filters={filters}
        onFiltersChange={(newFilters) => {
          setFilters(newFilters)
          setPage(0)
        }}
        providers={(providersData as any)?.results || providersData || []}
      />
      <Card sx={{ p: 2 }}>
        {/* Table */}
        <GenericTable<Payroll>
          data={rawList}
          loading={isLoading}
          keyExtractor={(p) => p.id}
          columns={[
            { id: 'provider', label: 'Prestador', accessor: 'provider_name' },
            { id: 'month', label: 'Mês', accessor: 'reference_month' },
            {
              id: 'status',
              label: 'Status',
              render: (p) => (
                <StatusChip
                  status={p.status as 'DRAFT' | 'CLOSED' | 'PAID'}
                  label={p.status_display}
                />
              ),
            },
            {
              id: 'base',
              label: 'Base',
              align: 'right',
              render: (p) => formatCurrency(p.base_value),
            },
            {
              id: 'earnings',
              label: 'Proventos',
              align: 'right',
              render: (p) => (
                <Box sx={{ color: 'success.main' }}>
                  +{formatCurrency(p.total_earnings)}
                </Box>
              ),
            },
            {
              id: 'discounts',
              label: 'Descontos',
              align: 'right',
              render: (p) => (
                <Box sx={{ color: 'error.main' }}>
                  -{formatCurrency(p.total_discounts)}
                </Box>
              ),
            },
            {
              id: 'net',
              label: 'Líquido',
              align: 'right',
              render: (p) => (
                <Typography fontWeight={700}>
                  {formatCurrency(p.net_value)}
                </Typography>
              ),
            },
            {
              id: 'actions',
              label: 'Ações',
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
          totalCount={(payrollsData as any)?.count || rawList.length}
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
        providers={(providersData as any)?.results || providersData || []}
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
    </Container>
  )
}

export default Payrolls
