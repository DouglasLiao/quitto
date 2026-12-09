import { Grid } from '@mui/material'
import { StatCard } from 'src/shared/components/stats/StatCard'
import { useQuery } from '@tanstack/react-query'
import { getPayrollStats } from 'src/features/payroll/api/payrollApi'
import { queryKeys } from 'src/shared/api/queryKeys'
import { useI18n } from 'src/i18n'

export const PayrollStats = () => {
  const { t } = useI18n()
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.payrolls.stats(),
    queryFn: getPayrollStats,
  })

  return (
    <Grid container spacing={2} sx={{ mb: 3 }}>
      <Grid size={{ xs: 12, md: 4 }}>
        <StatCard
          title={t('payroll.stats.total')}
          value={data?.total || 0}
          loading={isLoading}
        />
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        <StatCard
          title={t('payroll.stats.drafts')}
          value={data?.draft || 0}
          loading={isLoading}
        />
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        <StatCard
          title={t('payroll.stats.paid')}
          value={data?.paid || 0}
          color="success.main"
          loading={isLoading}
        />
      </Grid>
    </Grid>
  )
}
