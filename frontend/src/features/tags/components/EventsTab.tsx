import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Field, selectClass } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip } from '@/shared/components/StatusChip'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PAGE_SIZE, type TagEvent, useTagEvents } from '../api/tagsApi'
import { useReason } from './useReason'

const col = createColumns<TagEvent>()
const TYPES = [
  'PERSONALISE',
  'ISSUE',
  'INSTALL',
  'BIND',
  'VERIFY_OK',
  'VERIFY_FAIL',
  'TAMPER_OPEN',
  'BLOCK',
  'UNBLOCK',
  'RETIRE',
]

/** The history of every tag, or of one (``tag``). Append-only: nothing here can be edited. */
export function EventsTab({
  tag,
  onClearTag,
}: {
  tag: { id: string; uid: string } | null
  onClearTag: () => void
}) {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const reason = useReason()
  const [page, setPage] = useState(1)
  const [type, setType] = useState('')
  const [failed, setFailed] = useState(false)
  const q = useTagEvents({ type, tag: tag?.id ?? '', ...(failed ? { failed: '1' } : {}) }, page)

  const columns = col.columns([
    col.display({
      id: 'at',
      header: t('events.columns.at'),
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{formatDateTime(row.original.at, lang)}</span>
      ),
    }),
    col.display({
      id: 'type',
      header: t('events.columns.type'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.type === 'VERIFY_FAIL' ? 'critical' : 'neutral'}>
          {t(`eventType.${row.original.type}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'uid',
      header: t('events.columns.uid'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.uid}</span>,
    }),
    col.display({
      id: 'reason',
      header: t('events.columns.reason'),
      cell: ({ row }) => reason(row.original.reason),
    }),
    col.display({
      id: 'counter',
      header: t('events.columns.counter'),
      cell: ({ row }) =>
        row.original.counter === null ? '—' : formatNumber(row.original.counter, lang),
    }),
    col.display({
      id: 'by',
      header: t('events.columns.by'),
      cell: ({ row }) =>
        row.original.actor_name || <em className="text-muted">{t('events.system')}</em>,
    }),
    col.display({
      id: 'place',
      header: t('events.columns.place'),
      cell: ({ row }) => row.original.place || '—',
    }),
  ])

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end gap-3">
        {tag ? (
          <button
            type="button"
            className="min-h-11 rounded-md border border-line px-3 font-mono text-[13px]"
            onClick={onClearTag}
          >
            {tag.uid} ✕
          </button>
        ) : null}
        <Field label={t('events.type')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={type}
              onChange={(e) => {
                setType(e.target.value)
                setPage(1)
              }}
            >
              <option value="">{t('all')}</option>
              {TYPES.map((x) => (
                <option key={x} value={x}>
                  {t(`eventType.${x}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={failed}
            onChange={(e) => {
              setFailed(e.target.checked)
              setPage(1)
            }}
          />
          {t('events.failed')}
        </label>
      </div>
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('tabs.events')}
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          isLoading={q.isPending}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count}
          onPageChange={setPage}
          emptyTitle={t('empty')}
        />
      )}
    </div>
  )
}
