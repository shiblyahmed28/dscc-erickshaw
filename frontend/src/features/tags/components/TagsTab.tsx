import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { Button } from '@/shared/components/ui/button'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { PAGE_SIZE, type Tag, useTagActions, useTags } from '../api/tagsApi'
import { TagStatusChip } from './chips'

const col = createColumns<Tag>()
const KINDS = ['CHASSIS_CHIP', 'PLATE_NFC', 'PLATE_UHF', 'BODY_UHF']
const STATUSES = ['BLANK', 'PERSONALISED', 'ISSUED', 'INSTALLED', 'BOUND', 'BLOCKED', 'RETIRED']

export function TagsTab({ onHistory }: { onHistory: (tag: Tag) => void }) {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const [draft, setDraft] = useState('')
  const [filters, setFilters] = useState({ q: '', kind: '', status: '', bound: '' })
  const q = useTags(filters, page)
  const { block, unblock } = useTagActions()
  const [asking, setAsking] = useState<{ tag: Tag; unblocking: boolean } | null>(null)
  const set = (key: keyof typeof filters, value: string) => {
    setFilters((f) => ({ ...f, [key]: value }))
    setPage(1)
  }

  const columns = col.columns([
    col.display({
      id: 'uid',
      header: t('tags.columns.uid'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.uid}</span>,
    }),
    col.display({
      id: 'kind',
      header: t('tags.columns.kind'),
      cell: ({ row }) => t(`kind.${row.original.kind}`),
    }),
    col.display({
      id: 'batch',
      header: t('tags.columns.batch'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.batch_no}</span>,
    }),
    col.display({
      id: 'status',
      header: t('tags.columns.status'),
      cell: ({ row }) => <TagStatusChip status={row.original.status} />,
    }),
    col.display({
      id: 'bound',
      header: t('tags.columns.bound'),
      cell: ({ row }) =>
        row.original.bound_id ? (
          <span
            title={row.original.bound_id}
            className="block max-w-[16ch] truncate font-mono text-[12.5px]"
          >
            {t(`boundType.${row.original.bound_type}`, { defaultValue: row.original.bound_type })}{' '}
            {row.original.bound_id}
          </span>
        ) : (
          <span className="text-muted">—</span>
        ),
    }),
    col.display({
      id: 'counter',
      header: t('tags.columns.counter'),
      cell: ({ row }) =>
        row.original.last_counter === null ? '—' : formatNumber(row.original.last_counter, lang),
    }),
    col.display({
      id: 'tamper',
      header: t('tags.columns.tamper'),
      cell: ({ row }) => t(`tamper.${row.original.tamper_state}`),
    }),
    col.display({
      id: 'seen',
      header: t('tags.columns.seen'),
      cell: ({ row }) =>
        row.original.last_seen_at ? formatDateTime(row.original.last_seen_at, lang) : '—',
    }),
    col.display({
      id: 'actions',
      header: t('tags.columns.actions'),
      cell: ({ row }) => {
        const tag = row.original
        return (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" className="min-h-11" onClick={() => onHistory(tag)}>
              {t('tags.history')}
            </Button>
            <Can perm="tags.block">
              {tag.status === 'BLOCKED' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setAsking({ tag, unblocking: true })}
                >
                  {t('tags.unblock')}
                </Button>
              ) : tag.status !== 'RETIRED' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => setAsking({ tag, unblocking: false })}
                >
                  {t('tags.block')}
                </Button>
              ) : null}
            </Can>
          </div>
        )
      },
    }),
  ])

  return (
    <div className="grid gap-4">
      <form
        role="search"
        aria-label={t('tabs.tags')}
        className="flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          set('q', draft)
        }}
      >
        <TextField
          label={t('search')}
          value={draft}
          className="min-w-64 flex-1"
          onChange={(e) => setDraft(e.target.value)}
        />
        <Field label={t('tags.kind')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={filters.kind}
              onChange={(e) => set('kind', e.target.value)}
            >
              <option value="">{t('all')}</option>
              {KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`kind.${k}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('tags.status')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={filters.status}
              onChange={(e) => set('status', e.target.value)}
            >
              <option value="">{t('all')}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`status.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('tags.bound')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={filters.bound}
              onChange={(e) => set('bound', e.target.value)}
            >
              <option value="">{t('all')}</option>
              <option value="yes">{t('tags.boundYes')}</option>
              <option value="no">{t('tags.boundNo')}</option>
            </select>
          )}
        </Field>
        <Button type="submit" className="min-h-11">
          {t('find')}
        </Button>
      </form>
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('tabs.tags')}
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
      {asking ? (
        <ConfirmDialog
          open
          requireReason
          destructive={!asking.unblocking}
          title={asking.unblocking ? t('tags.unblockTitle') : t('tags.blockTitle')}
          description={`${asking.tag.uid}. ${asking.unblocking ? '' : t('tags.blockHelp')}`}
          confirmLabel={asking.unblocking ? t('tags.unblock') : t('tags.block')}
          onCancel={() => setAsking(null)}
          onConfirm={(reason) => {
            const run = asking.unblocking ? unblock : block
            run.mutate(
              { id: asking.tag.id, reason },
              {
                onSuccess: () =>
                  toast.success(asking.unblocking ? t('tags.unblocked') : t('tags.blocked')),
                onError: (e: unknown) => toast.error(apiError(e)),
                onSettled: () => setAsking(null),
              },
            )
          }}
        />
      ) : null}
    </div>
  )
}
