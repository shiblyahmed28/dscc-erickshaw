import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useManufacturers, useModels } from '@/features/vehicles/api/vehicleApi'
import { useApiError } from '@/shared/api/useApiError'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  allocationSheet,
  type AllocationRow,
  PAGE_SIZE,
  type Replacement,
  useAllocation,
  useAllocationActions,
  useAllocations,
  useReplacements,
} from '../api/tagsApi'
import { TagStatusChip } from './chips'

const col = createColumns<AllocationRow>()
const repCol = createColumns<Replacement>()

const ALLOCATION_VARIANT: Record<string, ChipVariant> = {
  PREPARED: 'neutral',
  HANDED_OVER: 'warning',
  RECEIVED: 'good',
  CLOSED: 'neutral',
}

function NewAllocation({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const { create } = useAllocationActions()
  const makers = useManufacturers()
  const [maker, setMaker] = useState('')
  const models = useModels('APPROVED', maker !== '')
  const [model, setModel] = useState('')
  const [quantity, setQuantity] = useState('')
  const [note, setNote] = useState('')
  if (makers.isError || models.isError) {
    return (
      <ErrorState
        onRetry={() => {
          if (makers.isError) void makers.refetch()
          if (models.isError) void models.refetch()
        }}
      />
    )
  }
  const mine = (models.data ?? []).filter((m) => m.manufacturer === maker)
  const ready = maker && model && Number(quantity) > 0
  return (
    <form
      aria-label={t('allocations.add')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        create.mutate(
          { manufacturer: maker, approved_model: model, quantity: Number(quantity), note },
          {
            onSuccess: () => {
              toast.success(t('allocations.created'))
              onDone()
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          },
        )
      }}
    >
      <h2 className="m-0 text-base font-semibold">{t('allocations.add')}</h2>
      <p className="m-0 text-sm text-muted">{t('allocations.addHelp')}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={t('allocations.maker')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={maker}
              onChange={(e) => {
                setMaker(e.target.value)
                setModel('')
              }}
            >
              <option value="">{t('allocations.pick')}</option>
              {(makers.data ?? []).map((m) => (
                <option key={m.id} value={m.id}>
                  {lang === 'bn' ? m.name_bn : m.name_en || m.name_bn}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label={t('allocations.model')}>
          {(id) => (
            <select
              id={id}
              className={selectClass}
              value={model}
              disabled={maker === ''}
              onChange={(e) => setModel(e.target.value)}
            >
              <option value="">{t('allocations.pick')}</option>
              {mine.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.model_name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <TextField
          label={t('allocations.quantity')}
          type="number"
          min={1}
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
        />
      </div>
      <TextField
        label={t('allocations.note')}
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" className="min-h-11" disabled={!ready || create.isPending}>
          {t('allocations.create')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>
          {t('common:action.cancel')}
        </Button>
      </div>
    </form>
  )
}

function Detail({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const q = useAllocation(id)
  const { handOver } = useAllocationActions()
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const a = q.data
  if (!a) return null
  return (
    <section
      aria-label={a.allocation_no}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="m-0 font-mono text-base font-semibold">{a.allocation_no}</h2>
        <StatusChip variant={ALLOCATION_VARIANT[a.status] ?? 'neutral'}>
          {t(`allocations.status.${a.status}`)}
        </StatusChip>
        <span className="text-sm text-muted">
          {a.numbers_by_dscc ? t('allocations.numbersDscc') : t('allocations.numbersMaker')}
        </span>
      </div>
      <div className="flex flex-wrap gap-2">
        {a.status === 'PREPARED' ? (
          <Button
            className="min-h-11"
            disabled={handOver.isPending}
            onClick={() =>
              handOver.mutate(a.id, {
                onSuccess: () => toast.success(t('allocations.handedOver')),
                onError: (e: unknown) => toast.error(apiError(e)),
              })
            }
          >
            {t('allocations.handOver')}
          </Button>
        ) : null}
        {a.has_pdf ? (
          <Button
            variant="outline"
            className="min-h-11"
            onClick={() =>
              void allocationSheet(a.id).catch((e: unknown) => toast.error(apiError(e)))
            }
          >
            {t('allocations.sheet')}
          </Button>
        ) : null}
        <Button variant="outline" className="min-h-11" onClick={onClose}>
          {t('allocations.close')}
        </Button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm" aria-label={t('allocations.lines')}>
          <thead>
            <tr className="text-left text-muted">
              <th className="p-2">{t('allocations.line.uid')}</th>
              <th className="p-2">{t('allocations.line.chassis')}</th>
              <th className="p-2">{t('allocations.line.status')}</th>
              <th className="p-2">{t('allocations.line.installed')}</th>
            </tr>
          </thead>
          <tbody>
            {a.lines.map((l) => (
              <tr key={l.id} className="border-t border-line">
                <td className="p-2 font-mono text-[12.5px]">{l.uid}</td>
                <td className="p-2 font-mono text-[12.5px]">{l.chassis_no || '—'}</td>
                <td className="p-2">
                  <TagStatusChip status={l.tag_status} />
                </td>
                <td className="p-2">{l.installed_at ? formatDate(l.installed_at, lang) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Replacements() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('REQUESTED')
  const q = useReplacements(status, page)
  const { decide } = useAllocationActions()
  const [open, setOpen] = useState<{ id: string; approve: boolean } | null>(null)
  const [note, setNote] = useState('')
  const columns = repCol.columns([
    repCol.display({
      id: 'allocation',
      header: t('replacements.columns.allocation'),
      cell: ({ row }) => (
        <span className="font-mono text-[12.5px]">{row.original.allocation_no}</span>
      ),
    }),
    repCol.display({
      id: 'maker',
      header: t('replacements.columns.maker'),
      cell: ({ row }) =>
        lang === 'bn' ? row.original.manufacturer_name.bn : row.original.manufacturer_name.en,
    }),
    repCol.display({
      id: 'chassis',
      header: t('replacements.columns.chassis'),
      cell: ({ row }) => (
        <span className="font-mono text-[12.5px]">{row.original.chassis_no || '—'}</span>
      ),
    }),
    repCol.display({
      id: 'old',
      header: t('replacements.columns.old'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.old_uid}</span>,
    }),
    repCol.display({
      id: 'reason',
      header: t('replacements.columns.reason'),
      cell: ({ row }) => row.original.reason,
    }),
    repCol.display({
      id: 'status',
      header: t('replacements.columns.status'),
      cell: ({ row }) => t(`replacements.status.${row.original.status}`),
    }),
    repCol.display({
      id: 'actions',
      header: '',
      cell: ({ row }) =>
        row.original.status === 'REQUESTED' ? (
          <span className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => setOpen({ id: row.original.id, approve: true })}
            >
              {t('replacements.approve')}
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setOpen({ id: row.original.id, approve: false })}
            >
              {t('replacements.reject')}
            </Button>
          </span>
        ) : null,
    }),
  ])
  return (
    <section className="grid gap-3">
      <h2 className="m-0 text-base font-semibold">{t('replacements.title')}</h2>
      <Field label={t('replacements.filter')}>
        {(id) => (
          <select
            id={id}
            className={`${selectClass} max-w-xs`}
            value={status}
            onChange={(e) => {
              setStatus(e.target.value)
              setPage(1)
            }}
          >
            <option value="">{t('all')}</option>
            {['REQUESTED', 'APPROVED', 'REJECTED'].map((s) => (
              <option key={s} value={s}>
                {t(`replacements.status.${s}`)}
              </option>
            ))}
          </select>
        )}
      </Field>
      {open ? (
        <form
          aria-label={t(open.approve ? 'replacements.approve' : 'replacements.reject')}
          className="grid gap-3 rounded-xl border border-line bg-surface p-4"
          onSubmit={(e) => {
            e.preventDefault()
            decide.mutate(
              { id: open.id, approve: open.approve, note: note.trim() },
              {
                onSuccess: () => {
                  toast.success(t('replacements.decided'))
                  setOpen(null)
                  setNote('')
                },
                onError: (error: unknown) => toast.error(apiError(error)),
              },
            )
          }}
        >
          <TextField
            label={t('replacements.note')}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <div className="flex gap-2">
            <Button type="submit" className="min-h-11" disabled={!note.trim() || decide.isPending}>
              {t(open.approve ? 'replacements.approve' : 'replacements.reject')}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setOpen(null)}
            >
              {t('allocations.close')}
            </Button>
          </div>
        </form>
      ) : null}
      {q.isError ? (
        <ErrorState onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          caption={t('replacements.title')}
          isLoading={q.isPending}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count}
          onPageChange={setPage}
          emptyTitle={t('replacements.empty')}
        />
      )}
    </section>
  )
}

/** DSCC's side of the chassis chips (X13.2): issue chips to a manufacturer within a model quota,
 * hand them over (the manufacturer signs for them in its portal) and decide replacement requests. */
export function AllocationsTab() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const [adding, setAdding] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const q = useAllocations({ status }, page)
  const columns = col.columns([
    col.display({
      id: 'no',
      header: t('allocations.columns.no'),
      cell: ({ row }) => (
        <span className="font-mono text-[12.5px]">{row.original.allocation_no}</span>
      ),
    }),
    col.display({
      id: 'maker',
      header: t('allocations.columns.maker'),
      cell: ({ row }) =>
        lang === 'bn' ? row.original.manufacturer_name.bn : row.original.manufacturer_name.en,
    }),
    col.display({
      id: 'model',
      header: t('allocations.columns.model'),
      cell: ({ row }) => row.original.model_name,
    }),
    col.display({
      id: 'quantity',
      header: t('allocations.columns.quantity'),
      cell: ({ row }) =>
        `${formatNumber(row.original.installed_count, lang)} / ${formatNumber(row.original.quantity, lang)}`,
    }),
    col.display({
      id: 'status',
      header: t('allocations.columns.status'),
      cell: ({ row }) => (
        <StatusChip variant={ALLOCATION_VARIANT[row.original.status] ?? 'neutral'}>
          {t(`allocations.status.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    col.display({
      id: 'date',
      header: t('allocations.columns.date'),
      cell: ({ row }) => formatDate(row.original.created_at, lang),
    }),
  ])
  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">{t('allocations.help')}</p>
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t('allocations.filter')}>
          {(id) => (
            <select
              id={id}
              className={`${selectClass} max-w-xs`}
              value={status}
              onChange={(e) => {
                setStatus(e.target.value)
                setPage(1)
              }}
            >
              <option value="">{t('all')}</option>
              {['PREPARED', 'HANDED_OVER', 'RECEIVED', 'CLOSED'].map((s) => (
                <option key={s} value={s}>
                  {t(`allocations.status.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Button className="min-h-11" onClick={() => setAdding(true)}>
          {t('allocations.add')}
        </Button>
      </div>
      {adding ? <NewAllocation onDone={() => setAdding(false)} /> : null}
      {selected ? <Detail id={selected} onClose={() => setSelected(null)} /> : null}
      {q.isError ? (
        <ErrorState onRetry={() => void q.refetch()} />
      ) : (
        <DataTable
          columns={columns}
          data={q.data?.results ?? []}
          getRowId={(r) => r.id}
          caption={t('tabs.allocations')}
          isLoading={q.isPending}
          page={page}
          pageSize={PAGE_SIZE}
          total={q.data?.count}
          onPageChange={setPage}
          onRowClick={(r) => setSelected(r.id)}
          emptyTitle={t('allocations.empty')}
        />
      )}
      <Replacements />
    </div>
  )
}
