import { Chip, type ChipProps } from '@mui/material'
import { getAllSubscriptions } from 'src/features/admin/api/superAdminApi'
import { GenericTable } from 'src/shared/components/table'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import { queryKeys } from 'src/shared/api/queryKeys'
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { useI18n } from 'src/i18n'

const Subscriptions = () => {
  const { t } = useI18n()
  const {
    data,
    isLoading,
    page,
    rowsPerPage,
    handlePageChange,
    handleRowsPerPageChange,
  } = usePaginatedListQuery({
    queryKey: queryKeys.subscriptions.list(),
    queryFn: ({ page, pageSize }) => getAllSubscriptions(page, pageSize),
  })

  const getStatusColor = (status: string): ChipProps['color'] => {
    switch (status) {
      case 'Ativa':
        return 'success'
      case 'Inativa':
        return 'error'
      case 'Expirada':
        return 'warning'
      default:
        return 'default'
    }
  }

  const subscriptions = data?.results || []

  return (
    <PageContainer>
      <PageHeader
        title={t('admin.subscriptions.title')}
        subtitle={t('admin.subscriptions.subtitle')}
      />

      <GenericTable
        data={subscriptions}
        loading={isLoading}
        keyExtractor={(sub) => sub.id}
        totalCount={data?.count || 0}
        page={page}
        rowsPerPage={rowsPerPage}
        onPageChange={handlePageChange}
        onRowsPerPageChange={handleRowsPerPageChange}
        columns={[
          {
            id: 'company_name',
            label: t('admin.approvals.colCompany'),
            accessor: 'company_name',
          },
          {
            id: 'plan_type',
            label: t('admin.subscriptions.colPlan'),
            render: (sub) => (
              <Chip
                label={sub.plan_type_display}
                size="small"
                color="primary"
                variant="outlined"
              />
            ),
          },
          {
            id: 'max_providers',
            label: t('admin.subscriptions.colMaxProviders'),
            render: (sub) =>
              sub.max_providers === null
                ? t('admin.subscriptions.unlimited')
                : sub.max_providers,
          },
          {
            id: 'price',
            label: t('admin.subscriptions.colPrice'),
            render: (sub) =>
              new Intl.NumberFormat('pt-BR', {
                style: 'currency',
                currency: 'BRL',
              }).format(Number(sub.price)),
          },
          {
            id: 'end_date',
            label: t('admin.subscriptions.colEndDate'),
            render: (sub) =>
              sub.end_date
                ? new Date(sub.end_date).toLocaleDateString('pt-BR')
                : t('admin.subscriptions.lifetime'),
          },
          {
            id: 'status',
            label: t('common.status'),
            render: (sub) => (
              <Chip
                label={sub.status_display}
                color={getStatusColor(sub.status_display)}
                size="small"
              />
            ),
          },
        ]}
      />
    </PageContainer>
  )
}

export default Subscriptions
