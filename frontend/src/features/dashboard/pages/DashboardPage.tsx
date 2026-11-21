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
import { useKpis, useMapSummary, usePipeline, useTrend } from '../api/dashboardApi'
import { ActivityFeed } from '../components/ActivityFeed'
import { ChannelChart, PipelineChart, RegistrationsChart, RevenueChart } from '../components/Charts'
import { DrilldownDrawer } from '../components/DrilldownDrawer'
import { FilterBar } from '../components/FilterBar'
import { InboxWidget } from '../components/InboxWidget'
import { KpiRow } from '../components/KpiRow'
import { ZoneCards } from '../components/ZoneCards'
import { ZoneMapCard } from '../components/ZoneMapCard'
import { filtersToParams, useDashboardFilters } from '../hooks/useDashboardFilters'
import type { DrilldownKpi } from '../types'

/** `/`: the admin dashboard. Every number comes from the reports API with the filters of the URL. */
export default function DashboardPage() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const qc = useQueryClient()
  const { filters, set, reset, isDefault, query } = useDashboardFilters()
  const [open, setOpen] = useState<DrilldownKpi | null>(null)
  const kpis = useKpis(query)
  const map = useMapSummary(query)
  const pipeline = usePipeline(query)
  const showRevenue = !!kpis.data?.revenue
  const revenueTrend = useTrend('revenue', query, showRevenue)
  const registrations = useTrend('registrations', query)
  const fetching = useIsFetching({ queryKey: ['dashboard'] }) > 0
  const k = kpis.data
  const pct = k && k.registered ? Math.round((k.eligible / k.registered) * 100) : 0
  return (
    <div className="grid gap-4">
      <PageHeader
        title={k ? t('headline', { pct: formatNumber(pct, lang) }) : t('title')}
        subtitle={k ? t('asof', { time: formatDateTime(k.asof, lang) }) : t('subtitle')}
      />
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
