import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import type { ChassisStatus } from '../types'

const VARIANT: Record<ChassisStatus, ChipVariant> = {
  AVAILABLE: 'good',
  RESERVED: 'warning',
  USED: 'neutral',
  BLOCKED: 'critical',
}

export function ChassisStatusChip({ status }: { status: ChassisStatus }) {
  const { t } = useTranslation('fleet')
  return <StatusChip variant={VARIANT[status]}>{t(`chassis.status.${status}`)}</StatusChip>
}
