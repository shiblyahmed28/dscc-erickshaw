import type { ChipVariant } from '@/shared/components/StatusChip'
import type { LicenceStatus } from './api/licenceApi'

export const LICENCE_STATUS_VARIANT: Record<LicenceStatus, ChipVariant> = {
  ACTIVE: 'good',
  EXPIRED: 'warning',
  SUSPENDED: 'critical',
  CANCELLED: 'critical',
  CLOSED: 'neutral',
}
