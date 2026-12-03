import type { ChipVariant } from '@/shared/components/StatusChip'
import type { AccidentStatus } from './api/accidentApi'
import type { CaseStatus } from './api/enforcementApi'

export const CASE_STATUS_VARIANT: Record<CaseStatus, ChipVariant> = {
  FILED: 'warning',
  SETTLED: 'good',
  FORWARDED_TO_COURT: 'critical',
  WITHDRAWN: 'neutral',
}

export const ACCIDENT_STATUS_VARIANT: Record<AccidentStatus, ChipVariant> = {
  REPORTED: 'warning',
  UNDER_INVESTIGATION: 'warning',
  CLOSED: 'good',
  FORWARDED: 'critical',
}
