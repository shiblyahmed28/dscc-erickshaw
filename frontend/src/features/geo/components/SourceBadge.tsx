import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import type { BoundarySource } from '../types'

/** Marks SAMPLE data so nobody mistakes it for official geography (ADR-016). */
export function SourceBadge({ source }: { source: BoundarySource | string }) {
  const { t } = useTranslation('geo')
  const variant = source === 'SAMPLE' ? 'warning' : 'good'
  return (
    <StatusChip variant={variant}>{t(`source.${source}`, { defaultValue: source })}</StatusChip>
  )
}
