import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useDrilldown } from '../api/dashboardApi'
import { DrilldownTable } from '../components/DrilldownTable'
import { FilterBar } from '../components/FilterBar'
import { useDashboardFilters } from '../hooks/useDashboardFilters'
import type { DrilldownKpi } from '../types'

const KPIS: DrilldownKpi[] = [
  'registered',
  'eligible',
  'not_eligible',
  'observed',
  'overdue',
  'fitness_expired',
  'suspended',
  'owners_over_limit',
  'out_of_zone',
  'in_review',
  'sla_breached',
  'revenue',
]

/** `/dashboard/list/:kpi`: every row behind a KPI, with the dashboard's filters (shareable URL). */
export default function DrilldownListPage() {
  const { t } = useTranslation('dashboard')
  const lang = useLang()
  const apiError = useApiError()
  const { kpi } = useParams()
  const { filters, set, reset, isDefault, query } = useDashboardFilters()
  const [page, setPage] = useState(1)
  const valid = KPIS.includes(kpi as DrilldownKpi) ? (kpi as DrilldownKpi) : null
  const q = useDrilldown(valid, query, page, 25)
  const rows = q.data?.results ?? []
  if (!valid) return <ErrorState message={t('list.unknown')} />
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t(`kpi.${valid}`)}
        subtitle={q.data ? t('drawer.count', { count: formatNumber(q.data.count, lang) }) : ''}
        actions={
          <Button asChild variant="outline" className="min-h-11">
            <Link to={`/?${new URLSearchParams(window.location.search).toString()}`}>
              {t('list.back')}
            </Link>
          </Button>
        }
      />
      <FilterBar
        filters={filters}
        onChange={(p) => {
          setPage(1)
          set(p)
        }}
        onReset={() => {
          setPage(1)
          reset()
        }}
        onRefresh={() => void q.refetch()}
        refreshing={q.isFetching}
        isDefault={isDefault}
      />
      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t('drawer.empty')} />
      ) : (
        <DrilldownTable kpi={valid} rows={rows} />
      )}
      {(q.data?.count ?? 0) > 25 ? (
        <div className="flex items-center gap-2">
          <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            {t('list.prev')}
          </Button>
          <span className="text-sm">{formatNumber(page, lang)}</span>
          <Button variant="outline" disabled={!q.data?.next} onClick={() => setPage(page + 1)}>
            {t('list.next')}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
