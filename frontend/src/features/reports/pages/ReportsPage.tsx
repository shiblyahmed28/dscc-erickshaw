import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useMe } from '@/shared/auth/useMe'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { apiFetch } from '@/shared/api/client'
import { EmptyState } from '@/shared/components/EmptyState'
import { Button } from '@/shared/components/ui/button'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { getFixedReportCatalog } from '../api/reportsApi'
import { ExportPanel } from '../components/ExportPanel'

type Definition = {
  id: string
  name_bn: string
  name_en: string
  dataset: string
  columns: string[]
  filters: Record<string, unknown>
  period: Record<string, unknown>
  created_by: string
  organisation: string
  is_shared: boolean
  created_at: string
}

type DefPage = {
  results: Definition[]
  count: number
}

/** Saved report definitions: view, run, and export saved reports. */
export default function ReportsPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  // the "export ready" notification links here with ?export=<id>
  const [params] = useSearchParams()
  const linked = params.get('export')
  const linkedPanel = linked ? (
    <Can perm="report.export">
      <ExportPanel key={linked} definitionId="" canExport initialExportId={linked} />
    </Can>
  ) : null
  const {
    data: rows,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['reports', 'saved'],
    queryFn: async () => {
      const res = await apiFetch<Definition[] | DefPage>('/reports/saved/')
      return Array.isArray(res) ? res : res.results
    },
  })

  if (isLoading) return <LoadingState />
  if (isError || !rows) {
    return (
      <ErrorState
        message={isError ? apiError(error) : t('reports.loadFailed')}
        onRetry={() => void refetch()}
      />
    )
  }

  if (rows.length === 0) {
    return (
      <div className="grid gap-4">
        <PageHeader title={t('reports.title')} />
        {linkedPanel}
        <EmptyState title={t('reports.noneFound')} />
        <Button onClick={() => navigate('/reports/new')}>{t('reports.createFirst')}</Button>
        <FixedReportsLinks />
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={t('reports.title')} />
        <Button onClick={() => navigate('/reports/new')}>{t('reports.createNew')}</Button>
      </div>
      {linkedPanel}
      <FixedReportsLinks />
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="bg-surface text-start">
              <th scope="col" className="p-2">
                {t('reports.name')}
              </th>
              <th scope="col" className="p-2">
                {t('reports.dataset')}
              </th>
              <th scope="col" className="p-2">
                {t('reports.columns')}
              </th>
              <th scope="col" className="p-2">
                {t('reports.created')}
              </th>
              <th scope="col" className="p-2">
                {t('reports.shared')}
              </th>
              <th scope="col" className="p-2">
                {t('reports.actions')}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => (
              <tr
                key={d.id}
                className="border-t border-line cursor-pointer hover:bg-soft"
                onClick={() => navigate(`/reports/${d.id}`)}
              >
                <td className="p-2 font-semibold">{lang === 'bn' ? d.name_bn : d.name_en}</td>
                <td className="p-2 text-sm">{d.dataset}</td>
                <td className="p-2 text-sm">{d.columns.join(', ')}</td>
                <td className="p-2 text-sm">{d.created_at.slice(0, 10)}</td>
                <td className="p-2 text-sm">{d.is_shared ? t('reports.yes') : t('reports.no')}</td>
                <td className="p-2 text-right">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={(e) => {
                      e.stopPropagation()
                      navigate(`/reports/${d.id}/run`)
                    }}
                  >
                    {t('reports.run')}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function FixedReportsLinks() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const me = useMe()
  const dsccStaff = me.data?.is_super_admin === true || me.data?.organisation?.kind === 'DSCC'
  const {
    data: catalog,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['reports', 'fixed', 'catalog'],
    queryFn: getFixedReportCatalog,
  })
  return (
    <section className="grid gap-2 rounded-xl border border-line bg-surface p-4">
      <h2 className="font-semibold">{t('reports.fixedReports')}</h2>
      {isLoading ? <p className="m-0 text-sm text-muted">{t('reports.loading')}</p> : null}
      {isError ? <p className="m-0 text-sm text-bad">{t('reports.loadFailed')}</p> : null}
      {catalog && catalog.length ? (
        <ol className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2">
          {catalog.map((entry) => (
            <li key={entry.key}>
              <Link
                className="grid gap-0.5 rounded-lg border border-line p-3 hover:bg-soft"
                to={`/reports/fixed/${entry.key}`}
              >
                <span className="text-xs text-muted">
                  {formatNumber(entry.number, lang)}.{' '}
                  {lang === 'bn' ? entry.title_bn : entry.title_en}
                </span>
                <span className="text-xs text-muted">
                  {lang === 'bn' ? entry.description_bn : entry.description_en}
                </span>
              </Link>
            </li>
          ))}
        </ol>
      ) : null}
      <div className="flex flex-wrap gap-3">
        {/* the list is for DSCC staff: the API refuses another organisation with 403 (B-020) */}
        <Can perm="report.operations">
          {dsccStaff ? (
            <Link
              className="min-h-11 inline-flex items-center underline"
              to="/applications/forms-outside-system"
            >
              {t('reports.outsideForms')}
            </Link>
          ) : null}
        </Can>
        <Can perm="finance.mushak_view">
          <Link className="min-h-11 inline-flex items-center underline" to="/mushak">
            {t('reports.mushak')}
          </Link>
        </Can>
        <Can perm="report.revenue">
          <Link
            className="min-h-11 inline-flex items-center underline"
            to="/reports/revenue-by-payee"
          >
            {t('reports.payeeRevenue')}
          </Link>
        </Can>
      </div>
    </section>
  )
}
