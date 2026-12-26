import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker, Tooltip } from 'react-leaflet'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { PAGE_SIZE, type WatchEvent, useWatchActions, useWatchEvents } from '../api/tagsApi'

const col = createColumns<WatchEvent>()
const RULES = [
  'TAG_UNKNOWN',
  'TAG_BLOCKED',
  'TAG_FAKE',
  'REG_NOT_LIVE',
  'FITNESS_EXPIRED',
  'FINES_DUE',
  'MOVED_PLATE',
  'CLONE_DISTANCE',
]
const STATUS_VARIANT: Record<string, ChipVariant> = {
  NEW: 'critical',
  ACKNOWLEDGED: 'warning',
  CASE_OPENED: 'good',
  DISMISSED: 'neutral',
}
const OPEN = ['NEW', 'ACKNOWLEDGED']

/** A map pin takes its colour from the theme (never a literal). */
function pin(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || 'currentColor'
}

/** The police watch list (X13.4): what the UHF readers flagged, in the officer's own area. A person
 * closes an event; nothing a reader sends later does. */
export default function WatchPage() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const navigate = useNavigate()
  const { acknowledge, dismiss, openCase } = useWatchActions()
  const [status, setStatus] = useState('open')
  const [rule, setRule] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [dismissing, setDismissing] = useState<WatchEvent | null>(null)
  const [note, setNote] = useState('')
  const q = useWatchEvents({ status, rule, q: search }, page)
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const rows = q.data?.results ?? []
  const pins = rows.filter((r) => r.latitude !== null && r.longitude !== null)
  const fail = (error: unknown) => toast.error(apiError(error))
  const columns = col.columns([
    col.display({
      id: 'rule',
      header: t('watch.cols.rule'),
      cell: ({ row }) => (
        <StatusChip variant={STATUS_VARIANT[row.original.status] ?? 'neutral'}>
          {t(`watch.rules.${row.original.rule}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'vehicle',
      header: t('watch.cols.vehicle'),
      cell: ({ row }) => (
        <span>
          <b>{row.original.registration_no || row.original.tag_uid || row.original.uid}</b>{' '}
          {row.original.plate_no_bn}
        </span>
      ),
    }),
    col.display({
      id: 'where',
      header: t('watch.cols.where'),
      cell: ({ row }) => row.original.reader_name,
    }),
    col.display({
      id: 'when',
      header: t('watch.cols.when'),
      cell: ({ row }) => formatDateTime(row.original.last_seen_at, lang),
    }),
    col.display({
      id: 'reads',
      header: t('watch.cols.reads'),
      cell: ({ row }) => formatNumber(row.original.read_count, lang),
    }),
    col.display({
      id: 'proof',
      header: t('watch.cols.proof'),
      cell: ({ row }) => (row.original.authentic ? t('watch.proven') : t('watch.unproven')),
    }),
    col.display({
      id: 'status',
      header: t('watch.cols.status'),
      cell: ({ row }) => t(`watch.statuses.${row.original.status}`),
    }),
    col.display({
      id: 'actions',
      header: '',
      cell: ({ row }) =>
        OPEN.includes(row.original.status) ? (
          <Can perm="watch.manage">
            <div className="flex flex-wrap gap-2">
              {row.original.status === 'NEW' ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => acknowledge.mutate({ id: row.original.id }, { onError: fail })}
                >
                  {t('watch.acknowledge')}
                </Button>
              ) : null}
              {row.original.vehicle_id ? (
                <Button
                  size="sm"
                  onClick={() =>
                    openCase.mutate(
                      { id: row.original.id },
                      {
                        onSuccess: (go) =>
                          navigate(
                            `/enforcement/new?subject=${go.subject_type}&id=${go.subject_id}`,
                          ),
                        onError: fail,
                      },
                    )
                  }
                >
                  {t('watch.fileCase')}
                </Button>
              ) : null}
              <Button size="sm" variant="outline" onClick={() => setDismissing(row.original)}>
                {t('watch.dismiss')}
              </Button>
            </div>
          </Can>
        ) : null,
    }),
  ])
  return (
    <div className="grid gap-4">
      <PageHeader title={t('watch.title')} subtitle={t('watch.subtitle')} />
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t('watch.cols.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={status}
              onChange={(e) => {
                setStatus(e.target.value)
                setPage(1)
              }}
            >
              <option value="open">{t('watch.statuses.open')}</option>
              <option value="">{t('watch.statuses.any')}</option>
              {['NEW', 'ACKNOWLEDGED', 'CASE_OPENED', 'DISMISSED'].map((s) => (
                <option key={s} value={s}>
                  {t(`watch.statuses.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('watch.cols.rule')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={rule}
              onChange={(e) => {
                setRule(e.target.value)
                setPage(1)
              }}
            >
              <option value="">{t('watch.statuses.any')}</option>
              {RULES.map((r) => (
                <option key={r} value={r}>
                  {t(`watch.rules.${r}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('watch.search')}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
      </div>
      {dismissing ? (
        <form
          aria-label={t('watch.dismiss')}
          className="grid gap-3 rounded-xl border border-line bg-surface p-4"
          onSubmit={(e) => {
            e.preventDefault()
            dismiss.mutate(
              { id: dismissing.id, note },
              {
                onSuccess: () => {
                  setDismissing(null)
                  setNote('')
                },
                onError: fail,
              },
            )
          }}
        >
          <TextField
            label={t('watch.dismissReason')}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <div className="flex gap-2">
            <Button type="submit" className="min-h-11" disabled={note.trim() === ''}>
              {t('watch.dismiss')}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setDismissing(null)}
            >
              {t('common:action.cancel')}
            </Button>
          </div>
        </form>
      ) : null}
      {pins.length > 0 ? (
        <BaseMap label={t('watch.map')} className="h-72">
          {pins.map((p) => (
            <CircleMarker
              key={p.id}
              center={[p.latitude as number, p.longitude as number]}
              radius={8}
              pathOptions={{ color: pin(p.status === 'NEW' ? '--bad' : '--muted') }}
            >
              <Tooltip>{`${t(`watch.rules.${p.rule}`)} · ${p.registration_no || p.tag_uid || p.uid}`}</Tooltip>
            </CircleMarker>
          ))}
        </BaseMap>
      ) : null}
      <DataTable
        columns={columns}
        data={rows}
        getRowId={(r) => r.id}
        caption={t('watch.title')}
        isLoading={q.isPending}
        page={page}
        pageSize={PAGE_SIZE}
        total={q.data?.count}
        onPageChange={setPage}
        emptyTitle={t('watch.none')}
      />
    </div>
  )
}
