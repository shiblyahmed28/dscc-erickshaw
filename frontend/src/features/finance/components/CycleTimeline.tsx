import { useTranslation } from 'react-i18next'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import type { CycleBox, CycleStatus } from '../types'

const TONE: Record<CycleStatus, string> = {
  UPCOMING: 'border-line bg-soft text-muted',
  OPEN: 'border-warn bg-warn/15 text-warn',
  COMPLIANT: 'border-good bg-good/15 text-good',
  OVERDUE: 'border-bad bg-bad/15 text-bad',
  WAIVED: 'border-line bg-soft text-muted line-through',
}

/** The twelve years of a registration as boxes: the colour and the word both say the status. */
export function CycleTimeline({ cycles, total = 12 }: { cycles: CycleBox[]; total?: number }) {
  const { t } = useTranslation('finance')
  const lang = useLang()
  const byNo = new Map(cycles.map((c) => [c.cycle_no, c]))
  return (
    <ol
      aria-label={t('cycle.title')}
      className="m-0 grid list-none grid-cols-4 gap-1.5 p-0 sm:grid-cols-6 lg:grid-cols-12"
    >
      {Array.from({ length: total }, (_, i) => i + 1).map((n) => {
        const c = byNo.get(n)
        return (
          <li
            key={n}
            data-status={c?.status ?? 'FUTURE'}
            title={
              c
                ? `${formatDate(c.period_start, lang)} – ${formatDate(c.period_end, lang)}`
                : undefined
            }
            className={cn(
              'grid min-h-14 content-center gap-0.5 rounded-lg border px-1 text-center text-xs',
              c ? TONE[c.status] : 'border-dashed border-line text-muted',
            )}
          >
            <strong className="text-sm">{formatNumber(n, lang)}</strong>
            <span>{c ? t(`cycle.status.${c.status}`) : t('cycle.future')}</span>
          </li>
        )
      })}
    </ol>
  )
}
