import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import type { CycleStatus, InvoiceStatus } from '../types'

const INVOICE: Record<InvoiceStatus, ChipVariant> = {
  UNPAID: 'warning',
  PARTIAL: 'warning',
  PAID: 'good',
  CANCELLED: 'neutral',
  REFUNDED: 'neutral',
}
const CYCLE: Record<CycleStatus, ChipVariant> = {
  UPCOMING: 'neutral',
  OPEN: 'warning',
  COMPLIANT: 'good',
  OVERDUE: 'critical',
  WAIVED: 'neutral',
}

export function InvoiceChip({ status, overdue }: { status: InvoiceStatus; overdue?: boolean }) {
  const { t } = useTranslation('finance')
  if (overdue) return <StatusChip variant="critical">{t('invoice.overdue')}</StatusChip>
  return <StatusChip variant={INVOICE[status]}>{t(`invoice.status.${status}`)}</StatusChip>
}

export function CycleChip({ status }: { status: CycleStatus }) {
  const { t } = useTranslation('finance')
  return <StatusChip variant={CYCLE[status]}>{t(`cycle.status.${status}`)}</StatusChip>
}
