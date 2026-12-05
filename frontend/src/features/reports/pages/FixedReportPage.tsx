import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { FixedExportPanel } from '../components/FixedExportPanel'
import { FixedReportFilterBar } from '../components/FixedReportFilterBar'
import { getFixedReport, getFixedReportCatalog } from '../api/reportsApi'
import type { FixedReportFilters } from '../types'

/** The columns whose values are money — they are shown with the money format. */
const MONEY_COLUMNS = new Set([
  'amount',
  'total',
  'paid_total',
  'due',
  'overdue',
  'arrears',
  'fine_amount',
  'paid',
  'unpaid',
  'gross',
  'refunded',
  'net',
])

/** The columns that hold a date. */
const DATE_COLUMNS = new Set([
  'issued_on',
  'valid_until',
  'valid_from',
  'valid_to',
  'renewal_due_on',
  'submitted_at',
  'issued_at',
  'filed_at',
  'sale_date',
  'licence_valid_to',
])

/** The columns that hold a count — they are shown with the number format. */
const COUNT_COLUMNS = new Set([
  'transactions',
  'registered',
  'eligible',
  'overdue',
  'quota_total',
  'quota_used',
  'quota_remaining',
  'capacity',
  'occupied',
  'row_count',
  'filed',
  'in_review',
  'breached',
  'garages',
  'charging_points',
])

const EMPTY_FILTERS: FixedReportFilters = {
  period: 'today',
  from: '',
  to: '',
  op_zone: '',
  ward: '',
  module: '',
  status: '',
}

function cell(value: unknown, column: string, lang: 'bn' | 'en'): string {
  if (value === null || value === undefined || value === '') return ''
  if (typeof value === 'boolean')
    return value ? (lang === 'bn' ? 'হ্যাঁ' : 'Yes') : lang === 'bn' ? 'না' : 'No'
  if (MONEY_COLUMNS.has(column)) return formatMoney(String(value), lang)
  if (DATE_COLUMNS.has(column)) return formatDate(String(value), lang)
  if (COUNT_COLUMNS.has(column)) return formatNumber(String(value), lang)
  return String(value)
}

/** X8.1: one pre-built report — the filters, the totals and the rows, with the export. */
export default function FixedReportPage() {
  const { t } = useTranslation('common')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const { key = '' } = useParams()
  const [filters, setFilters] = useState<FixedReportFilters>(EMPTY_FILTERS)
  const catalog = useQuery({
    queryKey: ['reports', 'fixed', 'catalog'],
    queryFn: getFixedReportCatalog,
  })
  const entry = catalog.data?.find((item) => item.key === key)
  const report = useQuery({
    queryKey: ['reports', 'fixed', key, filters],
    queryFn: () => getFixedReport(key, filters),
    enabled: Boolean(key),
  })

  if (catalog.isLoading || report.isLoading) return <LoadingState />
  if (catalog.isError || report.isError || !report.data) {
    return (
      <ErrorState
        message={
          catalog.error || report.error
            ? apiError(catalog.error ?? report.error)
            : t('reports.loadFailed')
        }
        onRetry={() => void catalog.refetch()}
      />
    )
  }

  const data = report.data
  const title = lang === 'bn' ? data.title_bn : data.title_en
  const totals = Object.entries(data.totals).filter(
    ([key]) => key !== 'by_state' && key !== 'open_states',
  )
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader title={title} />
        <Button variant="outline" className="min-h-11" onClick={() => navigate('/reports')}>
          {t('reports.back')}
        </Button>
      </div>
      {entry ? (
        <p className="m-0 text-sm text-muted">
          {lang === 'bn' ? entry.description_bn : entry.description_en}
        </p>
      ) : null}
      <FixedReportFilterBar
        filters={filters}
        onChange={setFilters}
        available={
          entry?.filters ?? ['period', 'from', 'to', 'op_zone', 'ward', 'module', 'status']
        }
      />
      {totals.length ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {totals.map(([name, value]) => (
            <div key={name} className="rounded-xl border border-line bg-surface p-3">
              <div className="text-xs text-muted">{t(`reports.totals.${name}`)}</div>
              <strong>
                {typeof value === 'number' ? formatNumber(value, lang) : String(value)}
              </strong>
            </div>
          ))}
        </div>
      ) : null}
      <FixedExportPanel reportKey={key} filters={filters} canExport />
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-surface text-start">
              {data.columns.map((column) => (
                <th
                  key={column}
                  scope="col"
                  className={`p-2 ${MONEY_COLUMNS.has(column) || COUNT_COLUMNS.has(column) ? 'text-end' : 'text-start'}`}
                >
                  {t(`reports.columnLabels.${column}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row, index) => (
              <tr key={index} className="border-t border-line">
                {data.columns.map((column) => (
                  <td
                    key={column}
                    className={`p-2 ${MONEY_COLUMNS.has(column) || COUNT_COLUMNS.has(column) ? 'text-end' : 'text-start'}`}
                  >
                    {cell(row[column], column, lang)}
                  </td>
                ))}
              </tr>
            ))}
            {data.rows.length === 0 ? (
              <tr>
                <td className="p-3 text-muted" colSpan={Math.max(data.columns.length, 1)}>
                  {t('reports.noRows')}
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}
