import { Chip, type ChipProps } from '@mui/material'
import { getAllSubscriptions } from 'src/features/admin/api/superAdminApi'
import { GenericTable } from 'src/shared/components/table'
import { usePaginatedListQuery } from 'src/shared/hooks/usePaginatedListQuery'
import { queryKeys } from 'src/shared/api/queryKeys'
import { PageContainer, PageHeader } from 'src/shared/components/layout'

const Subscriptions = () => {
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
        title="Assinaturas"
        subtitle="Planos contratados por todas as empresas"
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
          { id: 'company_name', label: 'Empresa', accessor: 'company_name' },
          {
            id: 'plan_type',
            label: 'Plano',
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
            label: 'Limite Prestadores',
            render: (sub) =>
              sub.max_providers === null ? 'Ilimitado' : sub.max_providers,
          },
          {
            id: 'price',
            label: 'Preço',
            render: (sub) =>
              new Intl.NumberFormat('pt-BR', {
                style: 'currency',
                currency: 'BRL',
              }).format(Number(sub.price)),
          },
          {
            id: 'end_date',
            label: 'Vencimento',
            render: (sub) =>
              sub.end_date
                ? new Date(sub.end_date).toLocaleDateString('pt-BR')
                : 'Vitalício',
          },
          {
            id: 'status',
            label: 'Status',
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
