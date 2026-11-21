import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'

const VARIANT: Record<string, ChipVariant> = {
  DRAFT: 'neutral',
  AWAITING_PAYMENT: 'warning',
  SUBMITTED: 'good',
  IN_REVIEW: 'good',
  RETURNED: 'warning',
  APPROVED: 'good',
  REJECTED: 'critical',
  ISSUED: 'good',
  APPEALED: 'warning',
  WITHDRAWN: 'neutral',
}

/** Status in words (colour is never the only signal). */
export function StateChip({ state }: { state: string }) {
  const { t } = useTranslation('applications')
  return <StatusChip variant={VARIANT[state] ?? 'neutral'}>{t(`state.${state}`)}</StatusChip>
}
