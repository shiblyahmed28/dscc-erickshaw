import { useTranslation } from 'react-i18next'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { todayDhaka } from '@/features/settings/lib/dates'
import { lastDays } from '../lib/lastDays'
import type { Trend } from '../types'

/** The last 14 days as ink bars, today's in sindoor, with the first and last date under them. */
export function InkBars({ trend, title }: { trend: Trend | undefined; title: string }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  // always the 14 days up to today (Dhaka), quiet days as zero: the last bar is today
  const points = trend ? lastDays(trend, todayDhaka()) : []
  const values = points.map((p) => p.value)
  const top = Math.max(1, ...values)
  return (
    <section aria-label={title} data-slot="ink-bars" className="grid content-start gap-1">
      <h3
        className="m-0 border-b border-ink pb-1.5 text-[1.3rem] font-normal"
        style={{ fontFamily: 'var(--font-head)' }}
      >
        {title}
      </h3>
      {points.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('nothi.bars.none')}</p>
      ) : (
        <>
          <div className="flex h-[70px] items-end gap-[3px] border-b border-ink pt-2.5">
            {points.map((p, i) => (
              <span
                key={p.bucket}
                role="img"
                aria-label={`${formatDate(p.bucket, lang)}: ${formatNumber(values[i] ?? 0, lang)}`}
                title={`${formatDate(p.bucket, lang)}: ${formatNumber(values[i] ?? 0, lang)}`}
                className={
                  i === points.length - 1 ? 'flex-1 bg-accent' : 'flex-1 bg-ink opacity-80'
                }
                style={{ height: `${Math.max(2, ((values[i] ?? 0) / top) * 100)}%` }}
              />
            ))}
          </div>
          <div className="flex justify-between text-[0.72rem] text-muted">
            <span>{formatDate(points[0]?.bucket ?? '', lang)}</span>
            <span>{formatDate(points[points.length - 1]?.bucket ?? '', lang)}</span>
          </div>
        </>
      )}
    </section>
  )
}
