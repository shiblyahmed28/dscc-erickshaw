import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import type { ZoneSummary } from '@/features/dashboard/types'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'

/** "অঞ্চল লাইন": one line per zone in the zone's own colour, registered against the target. */
export function ZoneLines({ zones }: { zones: ZoneSummary[] }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  return (
    <section
      aria-label={t('poth.zones.title')}
      data-slot="zone-lines"
      className="grid content-start gap-2 rounded-[var(--radius)] border border-line bg-surface p-4"
    >
      <h3 className="m-0 text-[1.05rem] font-semibold">{t('poth.zones.title')}</h3>
      {zones.length === 0 ? (
        <p className="m-0 text-sm text-muted">{t('zones.none')}</p>
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {zones.map((z) => {
            const pct = z.quota ? Math.min(100, Math.round((z.registered / z.quota) * 100)) : null
            return (
              <li key={z.op_zone_id} className="grid gap-1">
                <div className="flex items-baseline justify-between gap-2 text-[0.9rem]">
                  <Link to={`/zones/${z.code}`} className="min-h-11 content-center font-semibold">
                    {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
                  </Link>
                  <span style={{ fontFamily: 'var(--font-num)' }}>
                    {formatNumber(z.registered, lang)}
                    {pct !== null
                      ? ` / ${formatNumber(z.quota ?? 0, lang)} · ${formatNumber(pct, lang)}%`
                      : ''}
                  </span>
                </div>
                <span
                  role="img"
                  aria-label={pct !== null ? `${formatNumber(pct, lang)}%` : ''}
                  className="relative block h-1.5 rounded-full bg-soft"
                >
                  <i
                    className="absolute inset-y-0 left-0 rounded-full"
                    style={{ width: `${pct ?? 100}%`, backgroundColor: z.colour_hex }}
                  />
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
