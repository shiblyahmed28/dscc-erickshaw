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
  'sla_due_on',
  'occurred_on',
  'last_seen_at',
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
  'chips_allocated',
  'chips_handed_over',
  'chips_installed',
  'chips_verified',
  'chips_waiting',
  'registrations',
  'plates_ordered',
  'plates_bound',
  'plates_fitted',
  'old_plates',
  'old_plates_due',
  'plate_mismatches',
  'chip_mismatches',
  'clone_suspected',
  'tamper_open',
  'tags_blocked',
  'reads',
  'proven_reads',
  'watch_events',
  'watch_open',
  'watch_cases',
  'watch_dismissed',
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

/** The columns holding codes; the report sends the words of those it used (B-042). */
const CODE_COLUMNS = new Set([
  'approval_status',
  'breakdown',
  'channel',
  'decision',
  'fee_code',
  'invoice_kind',
  'key',
  'licence_kind',
  'licence_status',
  'model_status',
  'module',
  'payee',
  'payer_type',
  'payment_status',
  'place_kind',
  'reader_kind',
  'reader_status',
  'row_kind',
  'state',
  'status',
  'subject_type',
  'type',
])

type ValueLabels = Record<string, [string, string]>

function cell(value: unknown, column: string, lang: 'bn' | 'en', labels?: ValueLabels): string {
  if (value === null || value === undefined || value === '') return ''
  if (typeof value === 'boolean')
    return value ? (lang === 'bn' ? 'হ্যাঁ' : 'Yes') : lang === 'bn' ? 'না' : 'No'
  if (MONEY_COLUMNS.has(column)) return formatMoney(String(value), lang)
  if (DATE_COLUMNS.has(column)) return formatDate(String(value), lang)
  if (COUNT_COLUMNS.has(column)) return formatNumber(String(value), lang)
  const words = CODE_COLUMNS.has(column) ? labels?.[String(value)] : undefined
  return words ? words[lang === 'bn' ? 0 : 1] : String(value)
}

/**
 * The totals tiles.
 *
 * A total's **name** says what it is, but one name means two things: `overdue` is a **count**
 * in the registrations report (how many registrations are overdue) and a **sum of money** in
 * the fines report (how many taka are overdue). So the tile is formatted by the **value's** own
 * shape — the backend sends money as a decimal string and counts as a number — and only falls
 * back to the name's column kind when the value is a string that is not money.
 */
function totalCell(name: string, value: unknown, lang: 'bn' | 'en'): string {
  if (value === null || value === undefined || value === '') return ''
  if (typeof value === 'number') return formatNumber(value, lang)
  if (typeof value === 'string' && MONEY_TOTALS.has(name)) return formatMoney(value, lang)
  return cell(value, name, lang)
}

/** The totals whose names are money — the count that shares a name (`overdue`) is not in it. */
const MONEY_TOTALS = new Set([
  'gross',
  'refunded',
  'net',
  'due',
  'arrears',
  'fine_amount',
  'paid',
  'unpaid',
])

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
  const labelOf = (name: string) => data.column_labels?.[name]?.[lang === 'bn' ? 0 : 1] ?? name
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
        statusOptions={entry?.status_options ?? []}
      />
      {totals.length ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {totals.map(([name, value]) => (
            <div key={name} className="rounded-xl border border-line bg-surface p-3">
              <div className="text-xs text-muted">{t(`reports.totals.${name}`, labelOf(name))}</div>
              <strong>{totalCell(name, value, lang)}</strong>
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
                  {t(`reports.columnLabels.${column}`, labelOf(column))}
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
                    {cell(row[column], column, lang, data.value_labels)}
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
