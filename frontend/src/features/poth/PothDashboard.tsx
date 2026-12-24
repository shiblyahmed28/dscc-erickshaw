import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { displayName, useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Skeleton } from '@/shared/components/ui/skeleton'
import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'
import {
  useKpis,
  useMapSummary,
  usePipeline,
  useTrend,
} from '@/features/dashboard/api/dashboardApi'
import { ActivityFeed } from '@/features/dashboard/components/ActivityFeed'
import {
  ChannelChart,
  PipelineChart,
  RegistrationsChart,
  RevenueChart,
} from '@/features/dashboard/components/Charts'
import { DrilldownDrawer } from '@/features/dashboard/components/DrilldownDrawer'
import { FilterBar } from '@/features/dashboard/components/FilterBar'
import { ChassisProtectionBanner } from '@/features/settings/components/ChassisProtectionBanner'
import { ZoneMapCard } from '@/features/dashboard/components/ZoneMapCard'
import {
  filtersToParams,
  useDashboardFilters,
} from '@/features/dashboard/hooks/useDashboardFilters'
import type { DrilldownKpi } from '@/features/dashboard/types'
import { kpiItems } from '@/features/dashboard/lib/kpiItems'
import { MyTasks } from './MyTasks'
import { StatRow } from './StatRow'
import { TransitLine } from './TransitLine'
import { ZoneLines } from './ZoneLines'

type Tab = 'today' | 'pipeline' | 'zones' | 'collections'
const TABS: Tab[] = ['today', 'pipeline', 'zones', 'collections']

/** The Path (poth) officer dashboard (X12.5): the same data and drill-downs as classic, set as a
 * crumb, a greeting, four stats and four sub-tabs (today, pipeline, zones, collections). */
export function PothDashboard() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const qc = useQueryClient()
  const me = useMe()
  const { filters, set, reset, isDefault, query } = useDashboardFilters()
  const [tab, setTab] = useState<Tab>('today')
  const [service, setService] = useState('')
  const [open, setOpen] = useState<DrilldownKpi | null>(null)
  const kpis = useKpis(query)
  const map = useMapSummary(query)
  const pipeline = usePipeline(query, service)
  const registrations = useTrend('registrations', query)
  const k = kpis.data
  const showRevenue = !!k?.revenue
  const revenueTrend = useTrend('revenue', query, showRevenue)
  const fetching = useIsFetching({ queryKey: ['dashboard'] }) > 0
  const hour = Number(
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Dhaka',
      hour: '2-digit',
      hour12: false,
    }).format(new Date()),
  )
  const part = hour < 12 ? 'morning' : hour < 16 ? 'noon' : hour < 20 ? 'evening' : 'night'
  const crumb = new Intl.DateTimeFormat(lang === 'bn' ? 'bn-BD' : 'en-GB', {
    timeZone: 'Asia/Dhaka',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date())
  const name = displayName(me.data, lang)
  const canAct = access.has('approval.act')
  const zones = map.data?.zones ?? []
  const toggleZone = (id: string) =>
    set({
      zones: filters.zones.includes(id)
        ? filters.zones.filter((z) => z !== id)
        : [...filters.zones, id],
    })
  return (
    <div className="grid gap-4" data-slot="poth-dashboard">
      <PageHeader kicker={crumb} title={name ? t(`poth.greeting.${part}`, { name }) : t('title')} />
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
        <StatRow k={k} trend={registrations.data} canAct={canAct} onOpen={setOpen} />
      ) : (
        <Skeleton className="h-28 w-full" />
      )}
      <div
        role="tablist"
        aria-label={t('poth.tabs.label')}
        className="flex gap-1 border-b border-line"
      >
        {TABS.map((id) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`poth-tab-${id}`}
            aria-selected={tab === id}
            aria-controls="poth-panel"
            onClick={() => setTab(id)}
            className={cn(
              '-mb-px min-h-11 border-0 border-b-[3px] border-transparent bg-transparent px-4 text-[0.95rem] text-muted',
              tab === id && 'border-ink font-semibold text-ink',
            )}
          >
            {t(`poth.tabs.${id}`)}
          </button>
        ))}
      </div>
      <div
        id="poth-panel"
        role="tabpanel"
        aria-labelledby={`poth-tab-${tab}`}
        className="grid gap-4"
      >
        {tab === 'today' ? (
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
            {canAct ? <MyTasks /> : null}
            <ActivityFeed query={query} />
          </div>
        ) : null}
        {tab === 'pipeline' ? (
          <>
            <TransitLine pipeline={pipeline.data} service={service} onService={setService} />
            <section className="grid gap-4 md:grid-cols-2">
              <PipelineChart pipeline={pipeline.data} />
              <RegistrationsChart trend={registrations.data} />
            </section>
          </>
        ) : null}
        {tab === 'zones' ? (
          <div className="grid gap-4 lg:grid-cols-2">
            <ZoneMapCard zones={zones} onSelect={toggleZone} />
            <ZoneLines zones={zones} />
          </div>
        ) : null}
        {tab === 'collections' ? (
          showRevenue && k ? (
            <>
              {/* the revenue figure opens the paid invoices, as its tile does in the other looks */}
              <section
                aria-label={t('kpis.title')}
                className="grid grid-cols-[minmax(190px,320px)]"
              >
                {kpiItems(k, t, lang)
                  .filter((i) => i.key === 'revenue')
                  .map((i) => (
                    <button
                      key={i.key}
                      type="button"
                      data-kpi={i.key}
                      onClick={() => setOpen(i.key)}
                      className="grid min-h-11 content-start gap-1 rounded-[var(--radius)] border border-line bg-surface p-3.5 text-start text-ink hover:border-ink"
                    >
                      <span className="text-[0.82rem] text-muted">{i.label}</span>
                      <b className="text-[2rem] leading-none">{i.value}</b>
                    </button>
                  ))}
              </section>
              <section className="grid gap-4 md:grid-cols-2">
                <RevenueChart trend={revenueTrend.data} />
                <ChannelChart revenue={k.revenue} />
              </section>
            </>
          ) : (
            <p className="m-0 text-sm text-muted">{t('poth.collections.none')}</p>
          )
        ) : null}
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
