import type { ChipVariant } from '@/shared/components/StatusChip'
import type { CaseStatus } from './api/enforcementApi'

export const CASE_STATUS_VARIANT: Record<CaseStatus, ChipVariant> = {
  FILED: 'warning',
  SETTLED: 'good',
  FORWARDED_TO_COURT: 'critical',
  WITHDRAWN: 'neutral',
}
