import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Skeleton } from '@/shared/components/ui/skeleton'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { displayName, useMe } from '@/shared/auth/useMe'
import { useUiStyle } from '@/shared/style/context'
import { useKpis, useMapSummary, usePipeline, useTrend } from '../api/dashboardApi'
import { ActivityFeed } from '../components/ActivityFeed'
import { ChannelChart, PipelineChart, RegistrationsChart, RevenueChart } from '../components/Charts'
import { DrilldownDrawer } from '../components/DrilldownDrawer'
import { FilterBar } from '../components/FilterBar'
import { InboxWidget } from '../components/InboxWidget'
import { InkBars } from '../components/InkBars'
import { KpiRow } from '../components/KpiRow'
import { Ledger } from '../components/Ledger'
import { MyDesk } from '../components/MyDesk'
import { ZoneBars } from '../components/ZoneBars'
import { PothDashboard } from '@/features/poth/PothDashboard'
import { lede } from '../lib/lede'
import { ZoneCards } from '../components/ZoneCards'
import { ZoneMapCard } from '../components/ZoneMapCard'
import { ChassisProtectionBanner } from '@/features/settings/components/ChassisProtectionBanner'
import { addDays, todayDhaka } from '@/features/settings/lib/dates'
import { apiQuery, filtersToParams, useDashboardFilters } from '../hooks/useDashboardFilters'
import type { DrilldownKpi } from '../types'

/** `/`: the admin dashboard. Every number comes from the reports API with the filters of the URL. */
export default function DashboardPage() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const qc = useQueryClient()
  const { style } = useUiStyle()
  const me = useMe()
  const { filters, set, reset, isDefault, query } = useDashboardFilters()
  const [open, setOpen] = useState<DrilldownKpi | null>(null)
  const kpis = useKpis(query)
  const map = useMapSummary(query)
  const pipeline = usePipeline(query)
  const showRevenue = !!kpis.data?.revenue
  const revenueTrend = useTrend('revenue', query, showRevenue)
  const registrations = useTrend('registrations', query)
  // the nothi bars are always the last 14 days, whatever period the filter holds
  const today = todayDhaka()
  const inkQuery = apiQuery({ ...filters, period: 'custom', from: addDays(today, -13), to: today })
  const inkTrend = useTrend('registrations', inkQuery, style === 'nothi')
  const fetching = useIsFetching({ queryKey: ['dashboard'] }) > 0
  const k = kpis.data
  const pct = k && k.registered ? Math.round((k.eligible / k.registered) * 100) : 0
  if (style === 'poth') return <PothDashboard />
  if (style === 'nothi') {
    // the nothi dashboard (X12.4): the same data and drill-downs, set as a register
    const hour = Number(
      new Intl.DateTimeFormat('en-GB', {
        timeZone: 'Asia/Dhaka',
        hour: '2-digit',
        hour12: false,
      }).format(new Date()),
    )
    const part = hour < 12 ? 'morning' : hour < 16 ? 'noon' : hour < 20 ? 'evening' : 'night'
    const name = displayName(me.data, lang)
    const scope = map.data?.zones
      .filter((z) => filters.zones.includes(z.op_zone_id))
      .map((z) => z.code)
      .join(', ')
    return (
      <div className="grid gap-4">
        <PageHeader
          kicker={scope || t('nothi.scopeAll')}
          title={name ? t(`nothi.greeting.${part}`, { name }) : t('title')}
          subtitle={k ? lede(k, t, lang) : t('subtitle')}
        />
        <ChassisProtectionBanner />
        <FilterBar
          filters={filters}
          onChange={set}
          onReset={reset}
          onRefresh={() => void qc.invalidateQueries({ queryKey: ['dashboard'] })}
          refreshing={fetching}
          isDefault={isDefault}
        />
        {kpis.isError ? (
          <ErrorState message={apiError(kpis.error)} onRetry={() => void kpis.refetch()} />
        ) : k ? (
          <Ledger k={k} onOpen={setOpen} />
        ) : (
          <Skeleton className="h-24 w-full" />
        )}
        <div className="grid gap-7 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
          <div className="grid content-start gap-6">
            {access.has('approval.act') ? <MyDesk /> : null}
            <ActivityFeed query={query} />
          </div>
          <div className="grid content-start gap-6">
            <ZoneBars zones={map.data?.zones ?? []} />
            <InkBars trend={inkTrend.data} title={t('nothi.bars.registrations')} />
          </div>
        </div>
        <DrilldownDrawer
          kpi={open}
          query={query}
          urlQuery={filtersToParams(filters).toString()}
          onClose={() => setOpen(null)}
        />
      </div>
    )
  }
  return (
    <div className="grid gap-4">
      <PageHeader
        title={k ? t('headline', { pct: formatNumber(pct, lang) }) : t('title')}
        subtitle={k ? t('asof', { time: formatDateTime(k.asof, lang) }) : t('subtitle')}
      />
      <ChassisProtectionBanner />
      <FilterBar
        filters={filters}
        onChange={set}
        onReset={reset}
        onRefresh={() => void qc.invalidateQueries({ queryKey: ['dashboard'] })}
        refreshing={fetching}
        isDefault={isDefault}
      />
      {kpis.isError ? (
        <ErrorState message={apiError(kpis.error)} onRetry={() => void kpis.refetch()} />
      ) : k ? (
        <KpiRow k={k} onOpen={setOpen} />
      ) : (
        <Skeleton className="h-24 w-full" />
      )}
      <section className="grid gap-4 lg:grid-cols-2">
        <ZoneMapCard
          zones={map.data?.zones ?? []}
          onSelect={(id) =>
            set({
              zones: filters.zones.includes(id)
                ? filters.zones.filter((z) => z !== id)
                : [...filters.zones, id],
            })
          }
        />
        <ZoneCards
          zones={map.data?.zones ?? []}
          revenue={k?.revenue ?? null}
          selected={filters.zones}
          onSelect={(id) =>
            set({
              zones: filters.zones.includes(id)
                ? filters.zones.filter((z) => z !== id)
                : [...filters.zones, id],
            })
          }
        />
      </section>
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {showRevenue ? <RevenueChart trend={revenueTrend.data} /> : null}
        {showRevenue ? <ChannelChart revenue={k?.revenue ?? null} /> : null}
        <PipelineChart pipeline={pipeline.data} />
        <RegistrationsChart trend={registrations.data} />
      </section>
      <section className="grid gap-4 lg:grid-cols-2">
        {access.has('approval.act') ? <InboxWidget /> : null}
        <ActivityFeed query={query} />
      </section>
      <DrilldownDrawer
        kpi={open}
        query={query}
        urlQuery={filtersToParams(filters).toString()}
        onClose={() => setOpen(null)}
      />
    </div>
  )
}
