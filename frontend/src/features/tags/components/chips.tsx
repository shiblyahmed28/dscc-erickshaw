import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'

const STATUS_VARIANT: Record<string, ChipVariant> = {
  BLANK: 'neutral',
  PERSONALISED: 'neutral',
  ISSUED: 'neutral',
  INSTALLED: 'good',
  BOUND: 'good',
  BLOCKED: 'critical',
  RETIRED: 'neutral',
}

export function TagStatusChip({ status }: { status: string }) {
  const { t } = useTranslation('tags')
  return (
    <StatusChip variant={STATUS_VARIANT[status] ?? 'neutral'}>{t(`status.${status}`)}</StatusChip>
  )
}

const OUTCOME_VARIANT: Record<string, ChipVariant> = {
  PASS: 'good',
  FAIL: 'critical',
  IDENTIFIED: 'warning',
}

export function OutcomeChip({ outcome }: { outcome: string }) {
  const { t } = useTranslation('tags')
  return (
    <StatusChip variant={OUTCOME_VARIANT[outcome] ?? 'neutral'}>
      {t(`outcome.${outcome}`)}
    </StatusChip>
  )
}
