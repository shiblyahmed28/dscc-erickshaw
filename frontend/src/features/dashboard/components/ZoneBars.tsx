import { useTranslation } from 'react-i18next'
import { RecordLink } from '@/shared/auth/RecordLink'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { ZoneSummary } from '../types'

/** One ruled row per zone: name, a bar of registered e-rickshaws (a red tick where the quota is) and
 * the number. Opens the zone's page. */
export function ZoneBars({ zones }: { zones: ZoneSummary[] }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const top = Math.max(1, ...zones.map((z) => Math.max(z.registered, z.quota ?? 0)))
  return (
    <section aria-label={t('zones.title')} data-slot="zone-bars" className="grid content-start">
      <h3
        className="m-0 border-b border-ink pb-1.5 text-[1.3rem] font-normal"
        style={{ fontFamily: 'var(--font-head)' }}
      >
        {t('zones.title')}
      </h3>
      {zones.length === 0 ? (
        <p className="m-0 mt-2 text-sm text-muted">{t('zones.none')}</p>
      ) : (
        <ul className="m-0 grid list-none bg-surface p-0">
          {zones.map((z) => (
            <li
              key={z.op_zone_id}
              className="grid grid-cols-[110px_1fr_70px] items-center gap-2.5 border-b border-dashed border-line py-2 text-[0.9rem] last:border-b-0"
            >
              <RecordLink to={`/zones/${z.code}`} className="min-h-11 content-center text-inherit">
                {z.code} · {pickLang(z as unknown as Record<string, unknown>, 'name', lang)}
              </RecordLink>
              <span
                role="img"
                aria-label={`${formatNumber(z.registered, lang)}${z.quota ? ` / ${formatNumber(z.quota, lang)}` : ''}`}
                className="relative h-2.5 bg-soft"
              >
                <b
                  className="absolute inset-y-0 left-0 bg-ink"
                  style={{ width: `${(z.registered / top) * 100}%` }}
                />
                {z.quota ? (
                  <i
                    className="absolute -top-[3px] -bottom-[3px] w-0.5 bg-accent"
                    style={{ left: `${(z.quota / top) * 100}%` }}
                  />
                ) : null}
              </span>
              <span className="text-end" style={{ fontFamily: 'var(--font-num)' }}>
                {formatNumber(z.registered, lang)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
