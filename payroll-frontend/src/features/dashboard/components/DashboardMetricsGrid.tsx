import { Grid } from '@mui/material'
import {
  TrendingUp as TrendingUpIcon,
  TrendingDown as TrendingDownIcon,
  Receipt as ReceiptIcon,
  AttachMoney as MoneyIcon,
  People as PeopleIcon,
} from '@mui/icons-material'
import { StatCard } from 'src/shared/components/stats'
import { formatCurrency } from 'src/shared/utils/formatters'
import type { EnhancedDashboardStats } from 'src/shared/types'
import { useI18n } from 'src/i18n'

interface DashboardMetricsGridProps {
  stats?: EnhancedDashboardStats['stats']
  trends?: EnhancedDashboardStats['trends']
  loading?: boolean
}

/**
 * Grid of metric cards for the dashboard
 * Displays key statistics about payrolls and payments from backend
 */
export const DashboardMetricsGrid = ({
  stats,
  trends,
  loading = false,
}: DashboardMetricsGridProps) => {
  const { t } = useI18n()
  if (!stats) {
    return null
  }

  // Calculate trend indicator for value change
  const valueChange = trends?.period_vs_previous?.value_change || 0
  const TrendIcon = valueChange >= 0 ? TrendingUpIcon : TrendingDownIcon
  const trendColor = valueChange >= 0 ? 'success.main' : 'error.main'

  return (
    <>
      {/* Payment Stats - Row 1 */}
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.metrics.pendingPayments')}
          value={formatCurrency(stats.financial.pending_value)}
          icon={<MoneyIcon />}
          color="warning.main"
          loading={loading}
        />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.metrics.paidPayments')}
          value={formatCurrency(stats.financial.paid_value)}
          icon={<TrendingUpIcon />}
          color="success.main"
          loading={loading}
        />
      </Grid>

      {/* Payroll Stats */}
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.totalPayrolls')}
          value={stats.payrolls.total}
          icon={<ReceiptIcon />}
          color="primary.main"
          subtitle={t('dashboard.metrics.payrollsSubtitle', {
            draft: stats.payrolls.draft,
            paid: stats.payrolls.paid,
          })}
          loading={loading}
        />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.totalProviders')}
          value={stats.total_providers}
          icon={<PeopleIcon />}
          color="info.main"
          loading={loading}
        />
      </Grid>

      {/* Detailed Metrics - Row 2 */}
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.metrics.totalValue')}
          value={formatCurrency(stats.financial.total_value)}
          subtitle={
            valueChange !== 0
              ? t('dashboard.metrics.vsPreviousPeriod', {
                  change: `${valueChange >= 0 ? '+' : ''}${valueChange.toFixed(1)}`,
                })
              : t('dashboard.metrics.sumAllPayrolls')
          }
          icon={valueChange !== 0 ? <TrendIcon /> : undefined}
          color={valueChange !== 0 ? trendColor : undefined}
          loading={loading}
        />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.metrics.avgPerPayroll')}
          value={formatCurrency(stats.financial.average_payroll)}
          subtitle={t('dashboard.metrics.avgCalculated')}
          loading={loading}
        />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.closedPayrolls')}
          value={stats.payrolls.closed}
          color="info.main"
          subtitle={t('dashboard.awaitingPayment')}
          loading={loading}
        />
      </Grid>
      <Grid size={{ xs: 12, sm: 6, md: 3 }}>
        <StatCard
          title={t('dashboard.paidPayrolls')}
          value={stats.payrolls.paid}
          color="success.main"
          subtitle={
            trends && trends.monthly_growth_percentage !== 0
              ? t('dashboard.metrics.monthlyGrowth', {
                  growth: `${trends.monthly_growth_percentage >= 0 ? '+' : ''}${trends.monthly_growth_percentage.toFixed(1)}`,
                })
              : t('dashboard.metrics.finishedInPeriod')
          }
          loading={loading}
        />
      </Grid>
    </>
  )
}
