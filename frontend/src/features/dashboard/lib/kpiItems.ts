import type { TFunction } from 'i18next'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import type { DrilldownKpi, Kpis } from '../types'

export interface KpiItem {
  key: DrilldownKpi
  label: string
  value: string
  /** The small line under the number; empty when the tile has none. */
  note: string
  tone: 'up' | 'down' | 'neutral'
}

/** The headline numbers, as `KpiRow` shows them and `Ledger` (nothi) lists them: the same data,
 * labels and drill-downs. The revenue item is left out when the API sent no revenue. */
export function kpiItems(k: Kpis, t: TFunction<'dashboard'>, lang: 'bn' | 'en'): KpiItem[] {
  const n = (v: number) => formatNumber(v, lang)
  const pct = k.registered ? Math.round((k.eligible / k.registered) * 100) : 0
  const items: (KpiItem | null)[] = [
    {
      key: 'registered',
      label: t('kpi.registered'),
      value: n(k.registered),
      note: '',
      tone: 'neutral',
    },
    {
      key: 'eligible',
      label: t('kpi.eligible'),
      value: n(k.eligible),
      note: t('kpis.ofRegistered', { pct: n(pct) }),
      tone: pct >= 90 ? 'up' : 'down',
    },
    {
      key: 'observed',
      label: t('kpi.observed'),
      value: n(k.observed),
      note: t('kpis.window', { hours: n(k.windows.observed_hours) }),
      tone: 'neutral',
    },
    k.revenue
      ? {
          key: 'revenue',
          label: t('kpi.revenue'),
          value: formatMoney(k.revenue.total, lang, { compact: true }),
          note: '',
          tone: 'neutral',
        }
      : null,
    {
      key: 'in_review',
      label: t('kpi.in_review'),
      value: n(k.applications.in_review),
      note: t('kpis.breached', { count: n(k.applications.sla_breached) }),
      tone: k.applications.sla_breached > 0 ? 'down' : 'neutral',
    },
    {
      key: 'owners_over_limit',
      label: t('kpi.owners_over_limit'),
      value: n(k.owners_over_limit),
      note: '',
      tone: k.owners_over_limit > 0 ? 'down' : 'neutral',
    },
    {
      key: 'suspended',
      label: t('kpi.suspended'),
      value: n(k.suspended),
      note: t('kpis.penalised', { count: n(k.penalised) }),
      tone: 'neutral',
    },
  ]
  return items.filter((i): i is KpiItem => i !== null)
}
