import { useTranslation } from 'react-i18next'
import { StatusChip } from '@/shared/components/StatusChip'
import type { BoundarySource } from '../types'

/** Marks SAMPLE data so nobody mistakes it for official geography (ADR-016). */
export function SourceBadge({ source }: { source: BoundarySource | string }) {
  const { t } = useTranslation('geo')
  // traced-from-the-map shapes are real but not official: shown as neutral, never as "good"
  const variant =
    source === 'SAMPLE' ? 'warning' : source === 'DSCC_MAP_TRACED' ? 'neutral' : 'good'
  return (
    <StatusChip variant={variant}>{t(`source.${source}`, { defaultValue: source })}</StatusChip>
  )
}
