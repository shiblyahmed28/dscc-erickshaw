import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Can } from '@/shared/auth/Can'
import { formatMoney, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import type { Kpis, ZoneSummary } from '../types'

interface Props {
  zones: ZoneSummary[]
  revenue: Kpis['revenue']
  selected: string[]
  onSelect: (zoneId: string) => void
}

/** One card per zone: colour swatch, registered vs quota, eligible, observed, revenue (if allowed). */
export function ZoneCards({ zones, revenue, selected, onSelect }: Props) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  if (zones.length === 0) return <p className="m-0 text-sm text-muted">{t('zones.none')}</p>
  return (
    <ul className="m-0 grid list-none gap-2 p-0" aria-label={t('zones.title')}>
      {zones.map((z) => {
        const pct = z.quota ? Math.min(100, Math.round((z.registered / z.quota) * 100)) : null
        const on = selected.includes(z.op_zone_id)
        return (
          <li key={z.op_zone_id}>
            <div
              className={cn(
                'grid gap-1.5 rounded-xl border p-3',
                on ? 'border-brand bg-soft' : 'border-line',
              )}
            >
              <div className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="size-4 rounded-full border border-line"
                  style={{ backgroundColor: z.colour_hex }}
                />
                <button
                  type="button"
                  aria-pressed={on}
                  onClick={() => onSelect(z.op_zone_id)}
                  className="min-h-11 text-start font-semibold"
                >
                  {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                </button>
                <Can perm="page.zone_dashboard">
                  <Link to={`/zones/${z.code}`} className="ms-auto min-h-11 py-2 text-xs">
                    {t('zones.open')}
                  </Link>
                </Can>
              </div>
              <div className="flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted">
                <span>
                  {t('zones.registered')}:{' '}
                  <strong className="text-ink">{formatNumber(z.registered, lang)}</strong>
                  {z.quota ? ` / ${formatNumber(z.quota, lang)}` : ''}
                </span>
                <span>
                  {t('zones.eligible')}:{' '}
                  <strong className="text-ink">{formatNumber(z.eligible, lang)}</strong>
                </span>
                <span>
                  {t('zones.observed')}:{' '}
                  <strong className="text-ink">{formatNumber(z.observed, lang)}</strong>
                </span>
                {revenue ? (
                  <span>
                    {t('zones.revenue')}:{' '}
                    <strong className="text-ink">
                      {formatMoney(revenue.by_zone[z.op_zone_id] ?? 0, lang, { compact: true })}
                    </strong>
                  </span>
                ) : null}
              </div>
              {pct !== null ? (
                <div
                  role="progressbar"
                  aria-label={t('zones.quotaUse')}
                  aria-valuenow={pct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  className="h-2 overflow-hidden rounded-full bg-soft"
                >
                  <div className="h-full bg-brand" style={{ width: `${pct}%` }} />
                </div>
              ) : null}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
