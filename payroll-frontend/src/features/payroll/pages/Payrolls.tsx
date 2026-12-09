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

/**
 * Quantos prestadores carregar para o seletor do formulário. Entra na chave de
 * cache (queryKeys.providers.full) para não colidir com a lista de 1000 que a
 * tela de Configurações usa.
 */
const PROVIDERS_PAGE_SIZE = 100

const Payrolls = () => {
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
   * Invalida folhas (lista + detalhe) de uma vez.
   *
   * Substitui o par `setQueryData` + `invalidateQueries` que existia em cada
   * mutation: o invalidate disparava refetch imediato e descartava a
   * atualização manual, então as ~30 linhas de update otimista eram trabalho
   * jogado fora — e a chave `['payrolls', filters, page, rowsPerPage]`
   * replicava à mão a composição interna de usePaginatedListQuery (F-09).
   */
  const invalidatePayrolls = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: queryKeys.payrolls.all })
  }, [queryClient])

  /**
   * Opções compartilhadas pelas transições de status da folha.
   *
   * close/markAsPaid/reopen eram três blocos textualmente idênticos de ~35
   * linhas, variando apenas a mensagem de sucesso (F-09). É uma fábrica de
   * options — não um hook — para que os três useMutation continuem sendo
   * chamadas diretas e incondicionais no corpo do componente.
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
    statusMutationOptions(closePayroll, 'Folha fechada com sucesso!')
  )
  const markPaidMutation = useMutation(
    statusMutationOptions(markPayrollAsPaid, 'Folha marcada como paga!')
  )
  const reopenMutation = useMutation(
    statusMutationOptions(reopenPayroll, 'Folha reaberta com sucesso!')
  )

  const createMutation = useMutation({
    mutationFn: createPayroll,
    onSuccess: () => {
      invalidatePayrolls()
      setOpenForm(false)
      toast.success('Folha criada com sucesso!')
    },
    // extractApiError mostra a mensagem real do backend em vez de
    // "Request failed with status code 400" (F-08).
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
      toast.success('Folha atualizada com sucesso!')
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
      toast.success('Arquivo baixado com sucesso!')
    } catch {
      toast.error('Erro ao baixar arquivo')
    }
  }

  // getPayrolls() já declara Promise<PaginatedResponse<Payroll>>, então o
  // `as any` que existia aqui descartava uma tipagem correta (F-15).
  const rawList: Payroll[] = payrollsData?.results ?? []

  return (
    <PageContainer>
      <PageHeader
        title="Folhas de Pagamento"
        subtitle="Emissão, fechamento e pagamento das folhas"
        actions={
          <Button
            variant="contained"
            startIcon={<Add />}
            onClick={() => setOpenForm(true)}
          >
            Nova Folha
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
