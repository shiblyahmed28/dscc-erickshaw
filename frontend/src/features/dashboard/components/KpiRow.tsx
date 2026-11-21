import { useTranslation } from 'react-i18next'
import { KpiTile } from '@/shared/components/KpiTile'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { DrilldownKpi, Kpis } from '../types'

/** The seven headline tiles. Every tile opens the rows behind it (`onOpen`). The revenue tile is
 * left out when the API sent no revenue (the user has no revenue access). */
export function KpiRow({ k, onOpen }: { k: Kpis; onOpen: (kpi: DrilldownKpi) => void }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const n = (v: number) => formatNumber(v, lang)
  const pct = k.registered ? Math.round((k.eligible / k.registered) * 100) : 0
  return (
    <section
      aria-label={t('kpis.title')}
      className="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-3"
    >
      <KpiTile
        hero
        label={t('kpi.registered')}
        value={n(k.registered)}
        onClick={() => onOpen('registered')}
      />
      <KpiTile
        label={t('kpi.eligible')}
        value={n(k.eligible)}
        delta={t('kpis.ofRegistered', { pct: n(pct) })}
        deltaTone={pct >= 90 ? 'up' : 'down'}
        onClick={() => onOpen('eligible')}
      />
      <KpiTile
        label={t('kpi.observed')}
        value={n(k.observed)}
        delta={t('kpis.window', { hours: n(k.windows.observed_hours) })}
        onClick={() => onOpen('observed')}
      />
      {k.revenue ? (
        <KpiTile
          label={t('kpi.revenue')}
          value={formatMoney(k.revenue.total, lang, { compact: true })}
          tag={t('interim')}
          onClick={() => onOpen('revenue')}
        />
      ) : null}
      <KpiTile
        label={t('kpi.in_review')}
        value={n(k.applications.in_review)}
        delta={t('kpis.breached', { count: n(k.applications.sla_breached) })}
        deltaTone={k.applications.sla_breached > 0 ? 'down' : 'neutral'}
        onClick={() => onOpen('in_review')}
      />
      <KpiTile
        label={t('kpi.owners_over_limit')}
        value={n(k.owners_over_limit)}
        deltaTone={k.owners_over_limit > 0 ? 'down' : 'neutral'}
        onClick={() => onOpen('owners_over_limit')}
      />
      <KpiTile
        label={t('kpi.suspended')}
        value={n(k.suspended)}
        delta={t('kpis.penalisedLater')}
        onClick={() => onOpen('suspended')}
      />
    </section>
  )
}
