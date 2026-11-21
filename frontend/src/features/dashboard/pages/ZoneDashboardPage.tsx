import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { useZones } from '@/features/geo/api/geoApi'
import { useApiError } from '@/shared/api/useApiError'
import { useAccess } from '@/shared/auth/useAccess'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { apiQuery, filtersToParams, useDashboardFilters } from '../hooks/useDashboardFilters'
import { useTrend, usePipeline, useZonePage } from '../api/dashboardApi'
import { ActivityFeed } from '../components/ActivityFeed'
import { PipelineChart, RegistrationsChart, RevenueChart } from '../components/Charts'
import { DrilldownDrawer } from '../components/DrilldownDrawer'
import { FilterBar } from '../components/FilterBar'
import { InboxWidget } from '../components/InboxWidget'
import { KpiRow } from '../components/KpiRow'
import type { DrilldownKpi } from '../types'

/** `/zones/:code`: the dashboard of one operating zone, plus its ward table and top garages. */
export default function ZoneDashboardPage() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const access = useAccess()
  const qc = useQueryClient()
  const { code } = useParams()
  const zones = useZones()
  const zoneId = zones.data?.find((z) => z.code === code)?.id
  const { filters, set, reset, isDefault } = useDashboardFilters(zoneId)
  const query = apiQuery(filters)
  const [open, setOpen] = useState<DrilldownKpi | null>(null)
  const page = useZonePage(code, apiQuery({ ...filters, zones: [] }))
  const revenueTrend = useTrend('revenue', query, !!page.data?.kpis.revenue && !!zoneId)
  const registrations = useTrend('registrations', query, !!zoneId)
  const pipeline = usePipeline(query)
  if (page.isLoading || zones.isLoading) return <LoadingState />
  if (page.isError || !page.data)
    return <ErrorState message={apiError(page.error)} onRetry={() => void page.refetch()} />
  const z = page.data.zone
  const zoneName = pickLang(z as unknown as Record<string, unknown>, 'name', lang)
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('zone.title', { code: z.code, name: zoneName })}
        subtitle={z.quota ? t('zone.quota', { quota: formatNumber(z.quota, lang) }) : undefined}
        actions={
          <Link to="/" className="min-h-11 py-2">
            {t('zone.back')}
          </Link>
        }
      />
      <FilterBar
        filters={filters}
        onChange={set}
        onReset={reset}
        onRefresh={() => void qc.invalidateQueries({ queryKey: ['dashboard'] })}
        isDefault={isDefault}
        hideZones
      />
      <KpiRow k={page.data.kpis} onOpen={setOpen} />
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {page.data.kpis.revenue ? <RevenueChart trend={revenueTrend.data} /> : null}
        <PipelineChart pipeline={pipeline.data} />
        <RegistrationsChart trend={registrations.data} />
      </section>
      <section className="grid gap-4 lg:grid-cols-2">
        <div className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4">
          <h3 className="m-0 text-sm font-semibold">{t('zone.wards')}</h3>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse" aria-label={t('zone.wards')}>
              <thead>
                <tr>
                  {['ward', 'registered', 'eligible', 'observed', 'garages'].map((c) => (
                    <th
                      key={c}
                      scope="col"
                      className="px-2 py-1.5 text-start text-xs font-semibold text-muted"
                    >
                      {t(`zone.col.${c}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {page.data.wards.map((w) => (
                  <tr key={w.ward_id}>
                    <td className="border-t border-line px-2 py-2 text-sm">
                      {formatNumber(w.number, lang)}
                    </td>
                    <td className="border-t border-line px-2 py-2 text-sm">
                      {formatNumber(w.registered, lang)}
                    </td>
                    <td className="border-t border-line px-2 py-2 text-sm">
                      {formatNumber(w.eligible, lang)}
                    </td>
                    <td className="border-t border-line px-2 py-2 text-sm">
                      {formatNumber(w.observed, lang)}
                    </td>
                    <td className="border-t border-line px-2 py-2 text-sm">
                      {formatNumber(w.garages, lang)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="grid content-start gap-2 rounded-xl border border-line bg-surface p-4">
          <h3 className="m-0 text-sm font-semibold">{t('zone.garages')}</h3>
          {page.data.top_garages.length === 0 ? (
            <p className="m-0 text-sm text-muted">{t('zone.noGarages')}</p>
          ) : (
            <ol className="m-0 grid gap-1 ps-5 text-sm">
              {page.data.top_garages.map((g) => (
                <li key={g.garage_id}>
                  <strong>{lang === 'bn' ? g.name_bn : g.name_en || g.name_bn}</strong> ·{' '}
                  {g.garage_no} · {t('zone.vehicles', { count: formatNumber(g.vehicles, lang) })}
                </li>
              ))}
            </ol>
          )}
        </div>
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
