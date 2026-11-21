import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import type { StatusWord } from '../types'

const VARIANT: Record<StatusWord, ChipVariant> = {
  VALID: 'good',
  NOT_ELIGIBLE: 'warning',
  SUSPENDED: 'critical',
  CANCELLED: 'critical',
}

export function StatusWordChip({ status }: { status: StatusWord }) {
  const { t } = useTranslation('registration')
  return <StatusChip variant={VARIANT[status]}>{t(`status.${status}`)}</StatusChip>
}
