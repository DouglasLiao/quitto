export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type PaymentMethod = 'PIX' | 'TED' | 'TRANSFER'
export type PaymentStatus = 'PENDING' | 'PAID' | 'CANCELLED'
export type PayrollStatus = 'DRAFT' | 'CLOSED' | 'PAID'
export type ItemType = 'CREDIT' | 'DEBIT'

export interface Provider {
  id: number
  name: string
  /**
   * CPF (11 dígitos) ou CNPJ (14 dígitos), sem formatação.
   * Nullable no backend (infrastructure/models.py: null=True, blank=True), por
   * isso opcional aqui. Antes faltava no tipo e os consumidores usavam
   * `(provider as any).document` (F-15).
   */
  document?: string | null
  role: string
  salary_base?: string // Mantido por compatibilidade
  monthly_value: string
  monthly_hours: number
  advance_enabled: boolean
  advance_percentage: string
  // VT (Vale Transporte) - Dynamic calculation
  vt_enabled: boolean
  vt_fare: string
  vt_trips_per_day: number
  // Deprecated VT field
  vt_value: string
  payment_method: PaymentMethod
  pix_key?: string
  bank_name?: string
  bank_agency?: string
  bank_account?: string
  email?: string
  description?: string
}

export interface Payment {
  id: number
  provider: number
  provider_name?: string
  reference: string
  amount_base: string
  bonus: string
  discounts: string
  total_calculated: string
  status: PaymentStatus
  paid_at?: string
}

export interface PayrollItem {
  id: number
  type: ItemType
  type_display: string
  description: string
  amount: string
}

export interface Payroll {
  id: number
  provider: Provider
  provider_name: string
  reference_month: string

  // Salário proporcional
  hired_date?: string | null
  worked_days: number
  proportional_base_value: string

  status: PayrollStatus
  status_display: string

  // Valores base
  base_value: string
  hourly_rate: string
  advance_value: string
  remaining_value: string

  // Horas e Faltas
  overtime_hours_50: string
  holiday_hours: string
  night_hours: string
  late_minutes: number
  absence_days: number
  /** @deprecated Use absence_days instead */
  absence_hours: string

  // Descontos variáveis
  manual_discounts: string
  vt_value: string // Calculado automaticamente
  /** @deprecated VT discount is now included in total_discounts */
  vt_discount: string

  // Valores calculados - Proventos
  overtime_amount: string
  holiday_amount: string
  dsr_amount: string
  night_shift_amount: string
  total_earnings: string

  // Valores calculados - Descontos
  late_discount: string
  absence_discount: string
  dsr_on_absences: string
  total_discounts: string

  // Totais
  gross_value: string
  net_value: string

  // Metadados
  notes?: string
  closed_at?: string
  paid_at?: string
  created_at: string
  updated_at: string
}

export interface PayrollDetail extends Omit<Payroll, 'provider'> {
  items: PayrollItem[]
  provider: {
    id: number
    name: string
    role: string
    monthly_value: string
    vt_enabled: boolean
    vt_fare: string
    vt_trips_per_day: number
  }
}

export interface PayrollCreateData {
  provider_id: number
  reference_month: string
  hired_date?: string | null // NOVO: data de admissão (formato YYYY-MM-DD)
  overtime_hours_50?: number
  holiday_hours?: number
  night_hours?: number
  late_minutes?: number
  absence_days?: number // NOVO: dias de falta
  absence_hours?: number // Deprecated
  manual_discounts?: number
  advance_already_paid?: number
  notes?: string
}

// Enhanced dashboard stats with aggregations and trends
export interface EnhancedDashboardStats {
  stats: {
    total_providers: number
    payrolls: {
      total: number
      draft: number
      closed: number
      paid: number
    }
    financial: {
      total_value: number
      pending_value: number
      paid_value: number
      average_payroll: number
    }
  }
  monthly_aggregation: {
    [month: string]: {
      draft: { count: number; value: number }
      closed: { count: number; value: number }
      paid: { count: number; value: number }
      // Derived fields calculated by backend
      total_count: number
      total_value: number
      avg_value: number
    }
  }
  trends: {
    monthly_growth_percentage: number
    period_vs_previous: {
      payrolls_change: number
      value_change: number
    }
  }
  recent_activity: Payroll[]
}

export interface MonthlyData {
  [month: string]: {
    draft: number
    closed: number
    paid: number
    total: number
    draftValue: number
    closedValue: number
    paidValue: number
  }
}

export interface FinancialMetrics {
  monthlyGrowth: number
  avgMonthlyValue: number
  projectedNextMonth: number
  totalPending: number
  totalPaid: number
  cashFlow: number
}

export interface ChartPeriod {
  value: 3 | 6 | 12
  label: string
}

// ==================== SUPER ADMIN TYPES ====================

export interface Company {
  id: number
  name: string
  cnpj: string
  email: string
  phone: string
  is_active: boolean
  admin_count: number
  provider_count: number
  subscription_end_date?: string | null
  created_at: string
}

export type TransportVoucherType =
  | 'FIXED'
  | 'DYNAMIC_PER_DAY'
  | 'DYNAMIC_PER_TRIP'
export type BusinessDaysRule = 'WORKALENDAR' | 'FIXED_30'

export interface PayrollMathTemplate {
  id: number
  name: string
  description: string
  is_default?: boolean
  overtime_percentage: string
  night_shift_percentage: string
  holiday_percentage: string
  advance_percentage: string
  transport_voucher_type: TransportVoucherType
  transport_voucher_type_display: string
  business_days_rule: BusinessDaysRule
  business_days_rule_display: string
  created_at: string
  updated_at: string
}

export interface PayrollConfiguration {
  id: number
  company: number
  company_name: string
  overtime_percentage: string
  night_shift_percentage: string
  holiday_percentage: string
  advance_percentage: string
  transport_voucher_type: TransportVoucherType
  transport_voucher_type_display: string
  business_days_rule: BusinessDaysRule
  business_days_rule_display: string
  created_at: string
  updated_at: string
}

export type PlanType = 'BASIC' | 'PRO' | 'ENTERPRISE' | 'UNLIMITED'

export interface Subscription {
  id: number
  company: number
  company_name: string
  plan_type: PlanType
  plan_type_display: string
  max_providers: number | null
  price: string
  start_date: string
  end_date: string | null
  is_active: boolean
  status_display: string
  created_at: string
  updated_at: string
}

export interface SuperAdminStats {
  total_companies: number
  total_providers: number
  active_subscriptions: number
  mrr: number
  pending_approvals: number
}
