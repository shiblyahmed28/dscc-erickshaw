import { useTranslation } from 'react-i18next'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import { kpiItems } from '../lib/kpiItems'
import type { DrilldownKpi, Kpis } from '../types'

/** The nothi dashboard's ledger strip: the same numbers as `KpiRow`, set as the columns of a
 * register under a heavy rule. Each cell opens the rows behind it. */
export function Ledger({ k, onOpen }: { k: Kpis; onOpen: (kpi: DrilldownKpi) => void }) {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const items = kpiItems(k, t, lang)
  return (
    <section
      aria-label={t('kpis.title')}
      data-slot="ledger"
      className="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] border-t-2 border-b border-ink border-b-line bg-surface"
    >
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          onClick={() => onOpen(item.key)}
          data-kpi={item.key}
          className="grid min-h-11 content-start justify-items-start gap-0.5 border-0 border-r border-line bg-transparent px-4 py-3 text-start text-ink last:border-r-0 hover:bg-soft"
        >
          <span className="text-[0.8rem] text-muted">{item.label}</span>
          <b
            className={cn(
              'text-[1.9rem] leading-[1.1] font-normal',
              item.tone === 'down' && 'text-accent',
            )}
            style={{ fontFamily: 'var(--font-head)' }}
          >
            {item.value}
          </b>
          {item.note ? <small className="text-[0.8rem] text-muted">{item.note}</small> : null}
        </button>
      ))}
    </section>
  )
}
