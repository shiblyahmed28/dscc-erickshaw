import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import type { ChassisStatus } from '../types'

const VARIANT: Record<ChassisStatus, ChipVariant> = {
  AVAILABLE: 'good',
  RESERVED: 'warning',
  USED: 'neutral',
  BLOCKED: 'critical',
}

/** A frozen chassis keeps its status, but it cannot be sold, claimed or registered (X5.4). */
export function ChassisStatusChip({ status, frozen }: { status: ChassisStatus; frozen?: boolean }) {
  const { t } = useTranslation('fleet')
  if (frozen) return <StatusChip variant="critical">{t('chassis.status.FROZEN')}</StatusChip>
  return <StatusChip variant={VARIANT[status]}>{t(`chassis.status.${status}`)}</StatusChip>
}
