import { Chip, type ChipProps } from '@mui/material'
import { useI18n } from 'src/i18n'

/**
 * Status types for different entities in the system
 */
export type PaymentStatus = 'PENDING' | 'PAID' | 'CANCELLED'
export type PayrollStatus = 'DRAFT' | 'CLOSED' | 'PAID'

type AllStatusTypes = PaymentStatus | PayrollStatus

interface StatusConfig {
  labelKey: string
  color: ChipProps['color']
}

/**
 * Configuration mapping for all possible statuses
 */
const STATUS_CONFIG: Record<AllStatusTypes, StatusConfig> = {
  // Payment statuses
  PENDING: { labelKey: 'status.PENDING', color: 'warning' },
  PAID: { labelKey: 'status.PAID', color: 'success' },
  CANCELLED: { labelKey: 'status.CANCELLED', color: 'error' },

  // Payroll statuses
  DRAFT: { labelKey: 'status.DRAFT', color: 'warning' },
  CLOSED: { labelKey: 'status.CLOSED', color: 'info' },
}

interface StatusChipProps {
  status: AllStatusTypes
  label?: string
  size?: 'small' | 'medium'
}

export const StatusChip = ({
  status,
  label,
  size = 'small',
}: StatusChipProps) => {
  const { t } = useI18n()
  const config = STATUS_CONFIG[status]

  return (
    <Chip
      label={label || t(config.labelKey)}
      color={config.color}
      size={size}
    />
  )
}
