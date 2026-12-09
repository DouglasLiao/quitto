import { useState, useMemo } from 'react'
import dayjs from 'dayjs'
import {
  Box,
  Card,
  CardContent,
  Typography,
  Chip,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  Select,
  FormControl,
  InputLabel,
} from '@mui/material'
import { CustomMenuItem } from 'src/shared/components/menu'
import {
  Visibility as ViewIcon,
  Download as DownloadIcon,
  FilterList as FilterIcon,
} from '@mui/icons-material'
import { GenericTable, type Column } from 'src/shared/components/table'
import {
  getPayrollsByReferenceMonth,
  downloadProviderPayrollFile,
} from 'src/features/payroll/api/payrollApi'
import { formatCurrency } from 'src/shared/utils/formatters'
import { useToast } from 'src/shared/hooks/useToast'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import { queryKeys } from 'src/shared/api/queryKeys'
import { extractApiError } from 'src/shared/api/apiError'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { useI18n } from 'src/i18n'

interface Payroll {
  id: number
  provider_name: string
  reference_month: string
  status: string
  status_display: string
  net_value: string
  created_at: string
}

export default function ProviderPayments() {
  const { t } = useI18n()
  const [selectedPayroll, setSelectedPayroll] = useState<Payroll | null>(null)
  const toast = useToast()
  const [filterMonth, setFilterMonth] = useState('')
  const [filterStatus, setFilterStatus] = useState('')

  // Last 12 months (newest first). value is the MM/YYYY the filter expects;
  // label is the localized month name (dayjs pt-br locale is set globally).
  const monthOptions = useMemo(() => {
    const now = dayjs()
    return Array.from({ length: 12 }, (_, i) => {
      const m = now.subtract(i, 'month')
      const name = m.format('MMMM/YYYY')
      return {
        value: m.format('MM/YYYY'),
        label: name.charAt(0).toUpperCase() + name.slice(1),
      }
    })
  }, [])

  // Fetch payrolls
  const {
    data: payrolls,
    isLoading,
    page,
    rowsPerPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: queryKeys.providers.payrolls({ filterMonth, filterStatus }),
    queryFn: ({ page, pageSize }) =>
      getPayrollsByReferenceMonth({
        reference_month: filterMonth || undefined,
        status: filterStatus || undefined,
        page,
        page_size: pageSize,
      }),
  })

  const payrollsList = payrolls?.results ?? []
  const totalCount = payrolls?.count ?? payrollsList.length

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'DRAFT':
        return 'default'
      case 'CLOSED':
        return 'warning'
      case 'PAID':
        return 'success'
      default:
        return 'default'
    }
  }

  const handleDownload = async (payrollId: number) => {
    try {
      await downloadProviderPayrollFile(payrollId)
    } catch (error) {
      toast.error(extractApiError(error))
    }
  }

  return (
    <PageContainer>
      <PageHeader
        title={t('providers.myPayments')}
        subtitle={t('providers.myPaymentsSubtitle')}
      />

      {/* Filters */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box sx={{ display: 'flex', gap: 2, alignItems: 'center' }}>
            <FilterIcon />
            <FormControl sx={{ minWidth: 200 }}>
              <InputLabel>{t('payroll.referenceMonth')}</InputLabel>
              <Select
                value={filterMonth}
                onChange={(e) => {
                  setFilterMonth(e.target.value)
                  resetPage()
                }}
                label={t('payroll.referenceMonth')}
              >
                <CustomMenuItem value="">
                  {t('providers.filterAll')}
                </CustomMenuItem>
                {monthOptions.map((month) => (
                  <CustomMenuItem key={month.value} value={month.value}>
                    {month.label}
                  </CustomMenuItem>
                ))}
              </Select>
            </FormControl>
            <FormControl sx={{ minWidth: 200 }}>
              <InputLabel>{t('common.status')}</InputLabel>
              <Select
                value={filterStatus}
                onChange={(e) => {
                  setFilterStatus(e.target.value)
                  resetPage()
                }}
                label={t('common.status')}
              >
                <CustomMenuItem value="">
                  {t('providers.filterAll')}
                </CustomMenuItem>
                <CustomMenuItem value="DRAFT">
                  {t('status.DRAFT')}
                </CustomMenuItem>
                <CustomMenuItem value="CLOSED">
                  {t('status.CLOSED')}
                </CustomMenuItem>
                <CustomMenuItem value="PAID">{t('status.PAID')}</CustomMenuItem>
              </Select>
            </FormControl>
          </Box>
        </CardContent>
      </Card>

      <GenericTable<Payroll>
        data={payrollsList}
        loading={isLoading}
        keyExtractor={(p) => p.id}
        totalCount={totalCount}
        page={page}
        rowsPerPage={rowsPerPage}
        onPageChange={handlePageChange}
        onRowsPerPageChange={handleRowsPerPageChange}
        columns={
          [
            {
              id: 'reference',
              label: t('providers.colReference'),
              render: (p) => (
                <Typography variant="body2" fontWeight={500}>
                  {p.reference_month}
                </Typography>
              ),
            },
            {
              id: 'provider',
              label: t('providers.colProvider'),
              accessor: 'provider_name',
            },
            {
              id: 'net_value',
              label: t('providers.colNetValue'),
              align: 'right',
              render: (p) => (
                <Typography variant="body2" fontWeight={600} color="primary">
                  {formatCurrency(p.net_value)}
                </Typography>
              ),
            },
            {
              id: 'status',
              label: t('common.status'),
              align: 'center',
              render: (p) => (
                <Chip
                  label={p.status_display}
                  color={
                    getStatusColor(p.status) as
                      | 'default'
                      | 'primary'
                      | 'secondary'
                      | 'error'
                      | 'info'
                      | 'success'
                      | 'warning'
                  }
                  size="small"
                />
              ),
            },
            {
              id: 'date',
              label: t('providers.colDate'),
              align: 'center',
              render: (p) => (
                <Typography variant="caption">
                  {new Date(p.created_at).toLocaleDateString('pt-BR')}
                </Typography>
              ),
            },
            {
              id: 'actions',
              label: t('common.actions'),
              align: 'right',
              render: (p) => (
                <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                  <IconButton
                    size="small"
                    aria-label={t('providers.viewDetailsAria', {
                      month: p.reference_month,
                    })}
                    onClick={() => setSelectedPayroll(p)}
                  >
                    <ViewIcon />
                  </IconButton>
                  <IconButton
                    size="small"
                    aria-label={t('providers.downloadReceiptAria', {
                      month: p.reference_month,
                    })}
                    onClick={() => handleDownload(p.id)}
                  >
                    <DownloadIcon />
                  </IconButton>
                </Box>
              ),
            },
          ] as Column<Payroll>[]
        }
      />

      {/* Details Dialog */}
      <Dialog
        open={!!selectedPayroll}
        onClose={() => setSelectedPayroll(null)}
        maxWidth="md"
        fullWidth
        aria-labelledby="provider-payroll-dialog-title"
      >
        <DialogTitle id="provider-payroll-dialog-title">
          {t('providers.paymentDetailsTitle', {
            month: selectedPayroll?.reference_month ?? '',
          })}
        </DialogTitle>
        <DialogContent>
          {selectedPayroll && (
            <Box sx={{ pt: 2 }}>
              <Typography variant="h6" gutterBottom>
                {selectedPayroll.provider_name}
              </Typography>
              <Box
                sx={{ display: 'flex', justifyContent: 'space-between', mb: 2 }}
              >
                <Typography>{t('common.status')}:</Typography>
                <Chip
                  label={selectedPayroll.status_display}
                  color={getStatusColor(selectedPayroll.status)}
                  size="small"
                />
              </Box>
              <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                <Typography variant="h6">
                  {t('providers.netValueLabel')}
                </Typography>
                <Typography variant="h6" color="primary">
                  {formatCurrency(selectedPayroll.net_value)}
                </Typography>
              </Box>
            </Box>
          )}
        </DialogContent>
      </Dialog>
    </PageContainer>
  )
}
