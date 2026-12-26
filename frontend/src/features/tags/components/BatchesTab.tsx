import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { type Batch, PAGE_SIZE, useBatches, useTagActions, useTagOptions } from '../api/tagsApi'

const col = createColumns<Batch>()

function saveFile(name: string, content: unknown) {
  const blob = new Blob([JSON.stringify(content, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  URL.revokeObjectURL(url)
}

function OrderForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const options = useTagOptions()
  const { createBatch } = useTagActions()
  const [kind, setKind] = useState('CHASSIS_CHIP')
  const [supplier, setSupplier] = useState('')
  const [keyId, setKeyId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [uids, setUids] = useState('')
  const [note, setNote] = useState('')
  const known = uids
    .split(/\s*\n\s*/)
    .map((u) => u.trim())
    .filter(Boolean)
  const ready = supplier.trim() && keyId.trim() && (known.length > 0 || Number(quantity) > 0)
  return (
    <form
      aria-label={t('batches.add')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        createBatch.mutate(
          {
            kind: kind as never,
            supplier: supplier.trim(),
            key_id: keyId.trim(),
            ...(known.length ? { uids: known } : { quantity: Number(quantity) }),
            note,
          },
          {
            onSuccess: () => {
              toast.success(t('batches.created'))
              onDone()
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('batches.add')}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={t('batches.kind')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={kind}
              onChange={(e) => setKind(e.target.value)}
            >
              {(options.data?.kinds ?? ['CHASSIS_CHIP', 'PLATE_NFC', 'PLATE_UHF', 'BODY_UHF']).map(
                (k) => (
                  <option key={k} value={k}>
                    {t(`kind.${k}`)}
                  </option>
                ),
              )}
            </select>
          )}
        </Field>
        <Field label={t('batches.supplier')}>
          {(id) => (
            <>
              <input
                id={id}
                list={`${id}-suppliers`}
                className={`${selectClass} h-11`}
                value={supplier}
                onChange={(e) => setSupplier(e.target.value)}
              />
              <datalist id={`${id}-suppliers`}>
                {(options.data?.suppliers ?? []).map((s) => (
                  <option key={s} value={s} />
                ))}
              </datalist>
            </>
          )}
        </Field>
        <Field label={t('batches.keyId')}>
          {(id) => (
            <>
              <input
                id={id}
                list={`${id}-keys`}
                className={`${selectClass} h-11`}
                value={keyId}
                onChange={(e) => setKeyId(e.target.value)}
              />
              <datalist id={`${id}-keys`}>
                {(options.data?.key_ids ?? []).map((k) => (
                  <option key={k} value={k} />
                ))}
              </datalist>
            </>
          )}
        </Field>
        <TextField
          label={t('batches.quantity')}
          type="number"
          min={1}
          value={quantity}
          disabled={known.length > 0}
          onChange={(e) => setQuantity(e.target.value)}
        />
      </div>
      <Field label={t('batches.uids')}>
        {(id) => (
          <textarea
            id={id}
            rows={3}
            className="rounded-md border border-line bg-surface p-2 font-mono text-[13px]"
            value={uids}
            onChange={(e) => setUids(e.target.value)}
          />
        )}
      </Field>
      <TextField label={t('batches.note')} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" className="min-h-11" disabled={!ready || createBatch.isPending}>
          {t('batches.create')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>
          {t('common:action.cancel')}
        </Button>
      </div>
    </form>
  )
}

export function BatchesTab() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const [ordering, setOrdering] = useState(false)
  const [status, setStatus] = useState('')
  const q = useBatches({ status }, page)
  const options = useTagOptions()
  const { exportBatch, importManifest, closeBatch } = useTagActions()
  const pick = useRef<HTMLInputElement>(null)
  const [target, setTarget] = useState<string | null>(null)
  const fail = (e: unknown) => toast.error(apiError(e))

  const columns = col.columns([
    col.display({
      id: 'batchNo',
      header: t('batches.columns.batchNo'),
      cell: ({ row }) => (
        <span className="whitespace-nowrap font-mono text-[12.5px]">
          {row.original.batch_no}
          {row.original.simulated ? (
            <StatusChip variant="warning" className="ml-2">
              {t('batches.simulated')}
            </StatusChip>
          ) : null}
        </span>
      ),
    }),
    col.display({
      id: 'kind',
      header: t('batches.columns.kind'),
      cell: ({ row }) => t(`kind.${row.original.kind}`),
    }),
    col.display({
      id: 'supplier',
      header: t('batches.columns.supplier'),
      cell: ({ row }) => row.original.supplier,
    }),
    col.display({
      id: 'quantity',
      header: t('batches.columns.quantity'),
      cell: ({ row }) => formatNumber(row.original.quantity, lang),
    }),
    col.display({
      id: 'personalised',
      header: t('batches.columns.personalised'),
      cell: ({ row }) => formatNumber(row.original.personalised_count, lang),
    }),
    col.display({
      id: 'status',
      header: t('batches.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={row.original.status === 'CLOSED' ? 'neutral' : 'good'}>
          {t(`batchStatus.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'at',
      header: t('batches.columns.at'),
      cell: ({ row }) => formatDate(row.original.created_at, lang),
    }),
    col.display({
      id: 'actions',
      header: t('batches.columns.actions'),
      cell: ({ row }) => {
        const b = row.original
        return (
          <Can perm="tags.manage_batches">
            <div className="flex flex-wrap gap-2">
              {b.status === 'ORDERED' || b.status === 'ENCODED' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  disabled={exportBatch.isPending}
                  onClick={() =>
                    exportBatch.mutate(b.id, {
                      onSuccess: (file) => {
                        saveFile(`${b.batch_no}-encoding.json`, file)
                        toast.success(t('batches.exported'))
                      },
                      onError: fail,
                    })
                  }
                >
                  {t('batches.export')}
                </Button>
              ) : null}
              {b.status === 'ENCODED' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() => {
                    setTarget(b.id)
                    pick.current?.click()
                  }}
                >
                  {t('batches.import')}
                </Button>
              ) : null}
              {b.status === 'RECEIVED' ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="min-h-11"
                  onClick={() =>
                    closeBatch.mutate(b.id, {
                      onSuccess: () => toast.success(t('batches.closed')),
                      onError: fail,
                    })
                  }
                >
                  {t('batches.close')}
                </Button>
              ) : null}
            </div>
          </Can>
        )
      },
    }),
  ])

  return (
    <div className="grid gap-4">
      {options.data && !options.data.keys_configured ? (
        <p role="alert" className="m-0 rounded-md bg-warn/15 p-3 text-sm">
          {t('batches.noKeys')}
        </p>
      ) : null}
      {options.data?.simulator ? (
        <p className="m-0 text-sm text-muted">{t('batches.simulator')}</p>
      ) : null}
      <input
        ref={pick}
        type="file"
        accept="application/json,.json"
        className="sr-only"
        aria-label={t('batches.import')}
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (!file || !target) return
          importManifest.mutate(
            { id: target, file },
            {
              onSuccess: (result) =>
                toast.success(
                  result.already
                    ? t('batches.importedAgain')
                    : t('batches.imported', { count: result.created + result.personalised }),
                ),
              onError: fail,
            },
          )
        }}
      />
      <div className="flex flex-wrap items-end gap-3">
        <Can perm="tags.manage_batches">
          {ordering ? null : (
            <Button className="min-h-11" onClick={() => setOrdering(true)}>
              {t('batches.add')}
            </Button>
          )}
        </Can>
        <Field label={t('batches.columns.status')}>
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
              <option value="">{t('all')}</option>
              {['ORDERED', 'ENCODED', 'RECEIVED', 'CLOSED'].map((s) => (
                <option key={s} value={s}>
                  {t(`batchStatus.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>
      {ordering ? <OrderForm onDone={() => setOrdering(false)} /> : null}
      {q.isError ? (
        <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          caption={t('tabs.batches')}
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
