import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useTaskCounts } from '@/features/approvals/api/approvalApi'
import { kpiItems } from '@/features/dashboard/lib/kpiItems'
import type { DrilldownKpi, Kpis, Trend } from '@/features/dashboard/types'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { Sparkline } from './Sparkline'

/** The first four stats of the Path dashboard. "আপনার কাজ" is yours (the inbox counts), filled with
 * the signal colour; the other three are the same numbers, notes and drill-downs as `KpiRow`
 * (registered, eligible, in review). */
export function StatRow({
  k,
  trend,
  canAct,
  onOpen,
}: {
  k: Kpis
  trend: Trend | undefined
  canAct: boolean
  onOpen: (kpi: DrilldownKpi) => void
}) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const counts = useTaskCounts(canAct)
  const items = kpiItems(k, t, lang).filter((i) =>
    ['registered', 'eligible', 'in_review'].includes(i.key),
  )
  const spark = (trend?.points ?? []).map((p) => Number(p.value))
  const base =
    'grid min-h-11 content-start gap-1 rounded-[var(--radius)] border p-3.5 text-start text-ink'
  return (
    <section
      aria-label={t('kpis.title')}
      data-slot="stat-row"
      className="grid grid-cols-[repeat(auto-fit,minmax(190px,1fr))] gap-3"
    >
      {canAct ? (
        <Link
          to="/approvals"
          data-stat="mine"
          className={cn(
            base,
            'border-transparent bg-[var(--signal)] text-[var(--signal-ink)] no-underline',
          )}
        >
          <span className="text-[0.82rem] font-semibold">{t('poth.stat.mine')}</span>
          <b className="text-[2rem] leading-none">{formatNumber(counts.data?.mine ?? 0, lang)}</b>
          <span className="text-[0.8rem]">
            {t('poth.stat.overdue', {
              count: counts.data?.overdue ?? 0,
              n: formatNumber(counts.data?.overdue ?? 0, lang),
            })}
          </span>
        </Link>
      ) : null}
      {items.map((i) => (
        <button
          key={i.key}
          type="button"
          data-kpi={i.key}
          onClick={() => onOpen(i.key)}
          className={cn(base, 'border-line bg-surface hover:border-ink')}
        >
          <span className="text-[0.82rem] text-muted">{i.label}</span>
          <b className="text-[2rem] leading-none">{i.value}</b>
          {i.note ? (
            <span
              data-slot="delta"
              className={cn(
                'w-fit rounded-full px-2 text-[0.76rem] font-semibold',
                i.tone === 'down'
                  ? 'border border-accent bg-surface text-accent'
                  : 'bg-soft text-muted',
              )}
            >
              {i.note}
            </span>
          ) : null}
          {i.key === 'registered' ? <Sparkline values={spark} /> : null}
        </button>
      ))}
    </section>
  )
}
