import { useTranslation } from 'react-i18next'
import { KpiTile } from '@/shared/components/KpiTile'
import { useLang } from '@/shared/i18n/useLang'
import { kpiItems } from '../lib/kpiItems'
import type { DrilldownKpi, Kpis } from '../types'

/** The seven headline tiles. Every tile opens the rows behind it (`onOpen`). The revenue tile is
 * left out when the API sent no revenue (the user has no revenue access). The numbers come from
 * `kpiItems`, which the nothi `Ledger` reads too. */
export function KpiRow({ k, onOpen }: { k: Kpis; onOpen: (kpi: DrilldownKpi) => void }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  return (
    <section
      aria-label={t('kpis.title')}
      className="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-3"
    >
      {kpiItems(k, t, lang).map((i) => (
        <KpiTile
          key={i.key}
          hero={i.key === 'registered'}
          label={i.label}
          value={i.value}
          delta={i.note || undefined}
          deltaTone={i.tone === 'neutral' ? undefined : i.tone}
          onClick={() => onOpen(i.key)}
        />
      ))}
    </section>
  )
}
