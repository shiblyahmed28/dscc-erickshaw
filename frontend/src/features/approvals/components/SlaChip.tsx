import { useTranslation } from 'react-i18next'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { SlaState } from '../types'

const VARIANT: Record<SlaState, ChipVariant> = { GREEN: 'good', AMBER: 'warning', RED: 'critical' }

/** Deadline of a task: the state in words (never colour alone), and the date. */
export function SlaChip({
  state,
  dueOn,
  paused,
}: {
  state: SlaState
  dueOn: string | null
  paused?: boolean
}) {
  const { t } = useTranslation('approvals')
  const lang = useLang()
  if (paused) return <StatusChip variant="neutral">{t('sla.PAUSED')}</StatusChip>
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <StatusChip variant={VARIANT[state]}>{t(`sla.${state}`)}</StatusChip>
      {dueOn ? <span className="text-xs text-muted">{formatDate(dueOn, lang)}</span> : null}
    </span>
  )
}
