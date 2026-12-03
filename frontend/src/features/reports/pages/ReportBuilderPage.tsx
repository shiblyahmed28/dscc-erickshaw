import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { useMe } from '@/shared/auth/useMe'
import { Can } from '@/shared/auth/Can'
import { useApiError } from '@/shared/api/useApiError'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { formatMoney, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  createReportDefinition,
  deleteReportDefinition,
  getReportDatasets,
  getReportDefinition,
  runReport,
  toggleReportSharing,
  updateReportDefinition,
} from '../api/reportsApi'
import type { ReportDataset, ReportDefinition, ReportDefinitionInput, ReportRun } from '../types'
import { ExportPanel } from '../components/ExportPanel'
import { AreaSelect } from '../components/AreaSelect'
import { useWards, useZones } from '@/features/geo/api/geoApi'

type Props = { newReport?: boolean }

type EditorState = {
  name_bn: string
  name_en: string
  dataset: string
  columns: string[]
  period: string
  from: string
  to: string
  op_zone: string
  ward: string
  capacity: string
  status: string
  model_status: string
}

const EMPTY_EDITOR: EditorState = {
  name_bn: '',
  name_en: '',
  dataset: '',
  columns: [],
  period: 'all',
  from: '',
  to: '',
  op_zone: '',
  ward: '',
  capacity: '',
  status: '',
  model_status: '',
}

const PERIODS = ['all', 'today', '7d', '30d', 'month', 'fy', 'custom'] as const
/** The approved model's own statuses (fleet.enums.ModelStatus). */
const MODEL_STATUSES = ['PENDING', 'APPROVED', 'REJECTED', 'WITHDRAWN'] as const
const MONEY_COLUMNS = new Set([
  'amount',
  'total',
  'paid_total',
  'due',
  'overdue',
  'arrears',
  'fine_amount',
  'gross',
  'refunded',
  'net',
])

function fromDefinition(definition: ReportDefinition): EditorState {
  const period = definition.period
  const filters = definition.filters
  return {
    name_bn: definition.name_bn,
    name_en: definition.name_en,
    dataset: definition.dataset,
    columns: definition.columns,
    period: typeof period.period === 'string' ? period.period : 'all',
    from: typeof period.from === 'string' ? period.from : '',
    to: typeof period.to === 'string' ? period.to : '',
    op_zone: typeof filters.op_zone === 'string' ? filters.op_zone : '',
    ward: typeof filters.ward === 'string' ? filters.ward : '',
    // saved as text by this page, as a number by an API client: keep both
    capacity: ['2', '4'].includes(String(filters.capacity)) ? String(filters.capacity) : '',
    status: typeof filters.status === 'string' ? filters.status : '',
    model_status: typeof filters.model_status === 'string' ? filters.model_status : '',
  }
}

function definitionInput(editor: EditorState): ReportDefinitionInput {
  const filters: Record<string, unknown> = {}
  if (editor.op_zone.trim()) filters.op_zone = editor.op_zone.trim()
  if (editor.ward.trim()) filters.ward = editor.ward.trim()
  if (editor.capacity) filters.capacity = editor.capacity
  if (editor.status.trim()) filters.status = editor.status.trim()
  if (editor.model_status.trim()) filters.model_status = editor.model_status.trim()
  const period: Record<string, unknown> = { period: editor.period }
  if (editor.period === 'custom') {
    period.from = editor.from
    period.to = editor.to
  }
  return {
    name_bn: editor.name_bn.trim(),
    name_en: editor.name_en.trim(),
    dataset: editor.dataset,
    columns: editor.columns,
    filters,
    period,
  }
}

function isEditorStateValid(editor: EditorState): boolean {
  return Boolean(
    editor.name_bn.trim() &&
    editor.name_en.trim() &&
    editor.dataset &&
    editor.columns.length > 0 &&
    (editor.period !== 'custom' || (editor.from && editor.to)),
  )
}

/** The API answers a list or a page of rows; anything else (still loading, refused) is empty. */
function toOptions<T extends { id: string }>(data: T[] | undefined, label: (row: T) => string) {
  return Array.isArray(data) ? data.map((row) => ({ id: row.id, label: label(row) })) : []
}

function ReportResults({ result, dataset }: { result: ReportRun; dataset?: ReportDataset }) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const columnLabels = new Map(
    dataset?.columns.map((column) => [
      column.id,
      lang === 'bn' ? column.label_bn : column.label_en,
    ]),
  )
  const sums = Object.entries(result.totals.sums)
  return (
    <section className="grid gap-3" aria-labelledby="report-results-title">
      <h2 id="report-results-title" className="text-lg font-semibold">
        {t('reports.results')}
      </h2>
      <div className="flex flex-wrap gap-3">
        <div className="rounded-xl border border-line bg-surface p-3">
          <div className="text-xs text-muted">{t('reports.rowCount')}</div>
          <strong>{formatNumber(result.totals.row_count, lang)}</strong>
        </div>
        {sums.map(([key, value]) => (
          <div key={key} className="rounded-xl border border-line bg-surface p-3">
            <div className="text-xs text-muted">{columnLabels.get(key) ?? key}</div>
            <strong>
              {MONEY_COLUMNS.has(key)
                ? formatMoney(String(value), lang)
                : formatNumber(Number(value), lang)}
            </strong>
          </div>
        ))}
      </div>
      {result.truncated ? (
        <p role="status" className="m-0 text-sm text-warn">
          {t('reports.truncated', { shown: formatNumber(result.rows.length, lang) })}
        </p>
      ) : null}
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-surface text-start">
              {result.columns.map((column) => (
                <th scope="col" key={column} className="p-2 text-start">
                  {columnLabels.get(column) ?? column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, index) => (
              <tr key={index} className="border-t border-line">
                {result.columns.map((column) => (
                  <td key={column} className="p-2">
                    {typeof row[column] === 'boolean'
                      ? row[column]
                        ? t('reports.yes')
                        : t('reports.no')
                      : row[column] == null
                        ? ''
                        : String(row[column])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default function ReportBuilderPage({ newReport = false }: Props) {
  const { t } = useTranslation('common')
  const lang = useLang()
  const me = useMe()
  const { id = '' } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const apiError = useApiError()
  const queryClient = useQueryClient()
  const zones = useZones()
  const wards = useWards()
  const name = (row: { name_bn: string; name_en: string }) =>
    lang === 'bn' ? row.name_bn : row.name_en
  const isRun = location.pathname.endsWith('/run')
  const [editorOverride, setEditorOverride] = useState<{
    key: string
    value: Partial<EditorState>
  }>({ key: '', value: {} })
  const [exportReport, setExportReport] = useState(false)
  const datasetsQuery = useQuery({
    queryKey: ['reports', 'datasets'],
    queryFn: getReportDatasets,
  })
  const definitionQuery = useQuery({
    queryKey: ['reports', 'saved', id],
    queryFn: () => getReportDefinition(id),
    enabled: Boolean(id) && !newReport,
  })
  const runQuery = useQuery({
    queryKey: ['reports', 'run', id],
    queryFn: () => runReport(id),
    enabled: Boolean(id) && isRun,
  })

  const save = useMutation({
    mutationFn: () =>
      newReport
        ? createReportDefinition(definitionInput(editor))
        : updateReportDefinition(id, definitionInput(editor)),
    onSuccess: async (definition) => {
      await queryClient.invalidateQueries({ queryKey: ['reports', 'saved'] })
      toast.success(t('reports.saved'))
      navigate(`/reports/${definition.id}`)
    },
    onError: (error: unknown) => toast.error(apiError(error)),
  })
  const share = useMutation({
    mutationFn: () => toggleReportSharing(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['reports', 'saved', id] })
      await queryClient.invalidateQueries({ queryKey: ['reports', 'saved'] })
    },
    onError: (error: unknown) => toast.error(apiError(error)),
  })
  const remove = useMutation({
    mutationFn: () => deleteReportDefinition(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['reports', 'saved'] })
      navigate('/reports')
    },
    onError: (error: unknown) => toast.error(apiError(error)),
  })

  if (datasetsQuery.isLoading || (!newReport && definitionQuery.isLoading)) return <LoadingState />
  if (datasetsQuery.isError || (!newReport && definitionQuery.isError)) {
    const error = datasetsQuery.error ?? definitionQuery.error
    return (
      <ErrorState
        message={error ? apiError(error) : t('reports.loadFailed')}
        onRetry={() => {
          void datasetsQuery.refetch()
          if (!newReport) void definitionQuery.refetch()
        }}
      />
    )
  }

  const datasets = datasetsQuery.data ?? []
  const editorKey = newReport ? 'new' : id
  const baseEditor = newReport
    ? {
        ...EMPTY_EDITOR,
        dataset: datasets[0]?.id ?? '',
        columns: datasets[0]?.columns.map((column) => column.id) ?? [],
      }
    : definitionQuery.data
      ? fromDefinition(definitionQuery.data)
      : EMPTY_EDITOR
  const editor = {
    ...baseEditor,
    ...(editorOverride.key === editorKey ? editorOverride.value : {}),
  }
  const selectedDataset: ReportDataset | undefined = datasets.find(
    (dataset) => dataset.id === editor.dataset,
  )
  const definition = definitionQuery.data
  const canManage = Boolean(definition && definition.created_by === me.data?.id)
  const updateEditor = (patch: Partial<EditorState>) => {
    const current = editorOverride.key === editorKey ? editorOverride.value : {}
    setEditorOverride({ key: editorKey, value: { ...current, ...patch } })
  }

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <PageHeader
          title={
            newReport
              ? t('reports.createNew')
              : lang === 'bn'
                ? (definition?.name_bn ?? t('reports.title'))
                : (definition?.name_en ?? t('reports.title'))
          }
          subtitle={newReport ? undefined : definition?.dataset}
        />
        <Button variant="outline" className="min-h-11" onClick={() => navigate('/reports')}>
          {t('reports.back')}
        </Button>
      </div>
      <form
        className="grid gap-4 rounded-xl border border-line bg-surface p-4"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate()
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid gap-1 text-sm">
            {t('reports.nameBn')}
            <input
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              required
              value={editor.name_bn}
              onChange={(event) => updateEditor({ name_bn: event.target.value })}
              readOnly={!newReport && !canManage}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t('reports.nameEn')}
            <input
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              required
              value={editor.name_en}
              onChange={(event) => updateEditor({ name_en: event.target.value })}
              readOnly={!newReport && !canManage}
            />
          </label>
        </div>
        <label className="grid max-w-xl gap-1 text-sm">
          {t('reports.dataset')}
          <select
            className="min-h-11 rounded-md border border-line bg-canvas px-3"
            value={editor.dataset}
            disabled={!newReport && !canManage}
            onChange={(event) => {
              const next = datasets.find((dataset) => dataset.id === event.target.value)
              updateEditor({
                dataset: event.target.value,
                columns: next?.columns.map((column) => column.id) ?? [],
              })
            }}
          >
            {datasets.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>
                {lang === 'bn' ? dataset.label_bn : dataset.label_en}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium">{t('reports.columns')}</legend>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {selectedDataset?.columns.map((column) => (
              <label key={column.id} className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={editor.columns.includes(column.id)}
                  disabled={!newReport && !canManage}
                  onChange={(event) => {
                    const columns = event.target.checked
                      ? [...editor.columns, column.id]
                      : editor.columns.filter((value) => value !== column.id)
                    updateEditor({ columns })
                  }}
                />
                <span>{lang === 'bn' ? column.label_bn : column.label_en}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <label className="grid gap-1 text-sm">
            {t('reports.period')}
            <select
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              value={editor.period}
              onChange={(event) => updateEditor({ period: event.target.value })}
            >
              {PERIODS.map((period) => (
                <option key={period} value={period}>
                  {t(`reports.periodOptions.${period}`)}
                </option>
              ))}
            </select>
          </label>
          {editor.period === 'custom' ? (
            <>
              <label className="grid gap-1 text-sm">
                {t('reports.from')}
                <input
                  type="date"
                  className="min-h-11 rounded-md border border-line bg-canvas px-3"
                  required
                  value={editor.from}
                  onChange={(event) => updateEditor({ from: event.target.value })}
                />
              </label>
              <label className="grid gap-1 text-sm">
                {t('reports.to')}
                <input
                  type="date"
                  className="min-h-11 rounded-md border border-line bg-canvas px-3"
                  required
                  value={editor.to}
                  onChange={(event) => updateEditor({ to: event.target.value })}
                />
              </label>
            </>
          ) : null}
          <AreaSelect
            label={t('reports.zones')}
            hint={t('reports.noneMeansAll')}
            options={toOptions(zones.data, (zone) => `${zone.code} · ${name(zone)}`)}
            value={editor.op_zone}
            onChange={(op_zone) => updateEditor({ op_zone })}
          />
          <AreaSelect
            label={t('reports.wards')}
            hint={t('reports.noneMeansAll')}
            options={toOptions(
              wards.data,
              (ward) => `${formatNumber(ward.number, lang)} · ${name(ward)}`,
            )}
            value={editor.ward}
            onChange={(ward) => updateEditor({ ward })}
          />
          <label className="grid gap-1 text-sm">
            {t('reports.capacity')}
            <select
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              value={editor.capacity}
              onChange={(event) => updateEditor({ capacity: event.target.value })}
            >
              <option value="">{t('reports.all')}</option>
              <option value="2">2</option>
              <option value="4">4</option>
            </select>
          </label>
          <label className="grid gap-1 text-sm">
            {t('reports.status')}
            <input
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              value={editor.status}
              onChange={(event) => updateEditor({ status: event.target.value })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            {t('reports.modelStatus')}
            <select
              className="min-h-11 rounded-md border border-line bg-canvas px-3"
              value={editor.model_status}
              onChange={(event) => updateEditor({ model_status: event.target.value })}
            >
              <option value="">{t('reports.all')}</option>
              {MODEL_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {t(`reports.modelStatusValues.${value}`)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {(newReport || canManage) && (
          <div className="flex flex-wrap gap-2">
            <Button className="min-h-11" disabled={!isEditorStateValid(editor) || save.isPending}>
              {t('reports.save')}
            </Button>
            {!newReport ? (
              <>
                <Button
                  type="button"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => share.mutate()}
                >
                  {definition?.is_shared ? t('reports.stopSharing') : t('reports.share')}
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  className="min-h-11"
                  onClick={() => {
                    if (window.confirm(t('reports.confirmDelete'))) remove.mutate()
                  }}
                >
                  {t('reports.delete')}
                </Button>
              </>
            ) : null}
          </div>
        )}
        {!newReport && !canManage ? (
          <p className="text-sm text-muted">{t('reports.readOnlyShared')}</p>
        ) : null}
      </form>

      {!newReport && !isRun ? (
        <div className="flex flex-wrap items-center gap-3">
          <Button className="min-h-11" onClick={() => navigate(`/reports/${id}/run`)}>
            {t('reports.run')}
          </Button>
          <Can perm="report.export">
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setExportReport((value) => !value)}
            >
              {t('reports.export')}
            </Button>
          </Can>
          <Link className="text-sm underline" to="/reports">
            {t('reports.title')}
          </Link>
        </div>
      ) : null}
      {!newReport && isRun ? (
        <div className="grid gap-4">
          {runQuery.isLoading ? <LoadingState /> : null}
          {runQuery.isError ? (
            <ErrorState
              message={runQuery.error ? apiError(runQuery.error) : t('reports.loadFailed')}
              onRetry={() => void runQuery.refetch()}
            />
          ) : null}
          {runQuery.data ? (
            <ReportResults
              result={runQuery.data}
              dataset={datasets.find((dataset) => dataset.id === runQuery.data.dataset)}
            />
          ) : null}
          <Can perm="report.export">
            <ExportPanel definitionId={id} canExport={exportReport || isRun} />
          </Can>
        </div>
      ) : null}
      {!newReport && !isRun && exportReport ? (
        <Can perm="report.export">
          <ExportPanel definitionId={id} canExport />
        </Can>
      ) : null}
    </div>
  )
}
