import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Field, selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { DataTable } from '@/shared/components/DataTable'
import { createColumns } from '@/shared/components/dataTableColumns'
import { ErrorState } from '@/shared/components/ErrorState'
import { StatusChip, type ChipVariant } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { uploadFile } from '@/shared/files/upload'
import { formatDate } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import {
  type OldPlate,
  type PlateCheck,
  type PlateOrder,
  PAGE_SIZE,
  plateOrderSheet,
  useOldPlates,
  usePlateActions,
  usePlateOrders,
} from '../api/tagsApi'
import { useReason } from './useReason'

const orderCol = createColumns<PlateOrder>()
const oldCol = createColumns<OldPlate>()

const STATUS_VARIANT: Record<string, ChipVariant> = {
  ORDERED: 'warning',
  BOUND: 'warning',
  FITTED: 'good',
  CANCELLED: 'neutral',
}

/** What a plate check reached: the level, the legs and, for a leg that failed, why. Officers only. */
export function PlateResult({ check }: { check: PlateCheck }) {
  const { t } = useTranslation('tags')
  const reason = useReason()
  const reg = check.registration as { registration_no?: string; plate_no_bn?: string } | null
  return (
    <div
      role="status"
      data-testid="plate-result"
      className="grid gap-1 rounded-lg border border-line bg-surface p-3 text-sm"
    >
      <div className="flex flex-wrap items-center gap-2">
        <StatusChip variant={check.ok ? 'good' : 'critical'}>
          {t(`plates.level.${check.level}`)}
        </StatusChip>
        {reg?.registration_no ? <b>{reg.registration_no}</b> : null}
        {reg?.plate_no_bn ? <span>{reg.plate_no_bn}</span> : null}
      </div>
      {!check.rfid_checked ? <p className="m-0 text-warn">{t('plates.rfidNotChecked')}</p> : null}
      {check.old_plate ? <p className="m-0 text-muted">{t('plates.oldPlate')}</p> : null}
      {check.reason ? <p className="m-0 text-bad">{reason(check.reason)}</p> : null}
      {check.retry ? <p className="m-0 text-muted">{t('tap.retry')}</p> : null}
    </div>
  )
}

function CheckForm({
  onResult,
  fixedQr,
  label,
  run,
  withPhoto,
}: {
  onResult: (check: PlateCheck) => void
  fixedQr?: string
  label: string
  run: (v: { qr: string; nfc: string; chassis: string; photo: string }) => Promise<PlateCheck>
  withPhoto?: boolean
}) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const [qr, setQr] = useState(fixedQr ?? '')
  const [nfc, setNfc] = useState('')
  const [chassis, setChassis] = useState('')
  const [photo, setPhoto] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const ready = qr.trim() !== '' && (withPhoto ? nfc.trim() !== '' && photo !== null : true)
  return (
    <form
      aria-label={label}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        setBusy(true)
        void (async () => {
          try {
            const fileId =
              withPhoto && photo
                ? (await uploadFile({ file: photo, purpose: 'VEHICLE_PHOTO' })).id
                : ''
            onResult(
              await run({ qr: qr.trim(), nfc: nfc.trim(), chassis: chassis.trim(), photo: fileId }),
            )
          } catch (error) {
            toast.error(apiError(error))
          } finally {
            setBusy(false)
          }
        })()
      }}
    >
      <h3 className="m-0 text-base font-semibold">{label}</h3>
      <TextField label={t('plates.qr')} value={qr} onChange={(e) => setQr(e.target.value)} />
      <TextField label={t('plates.nfc')} value={nfc} onChange={(e) => setNfc(e.target.value)} />
      <TextField
        label={t('plates.chassisChip')}
        value={chassis}
        onChange={(e) => setChassis(e.target.value)}
      />
      {withPhoto ? (
        <Field label={t('plates.photo')}>
          {(id) => (
            <input
              id={id}
              type="file"
              accept="image/*"
              onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
            />
          )}
        </Field>
      ) : null}
      <div>
        <Button type="submit" className="min-h-11" disabled={!ready || busy}>
          {t('plates.run')}
        </Button>
      </div>
    </form>
  )
}

function BindForm({ order, onDone }: { order: PlateOrder; onDone: () => void }) {
  const { t } = useTranslation('tags')
  const apiError = useApiError()
  const { bind } = usePlateActions()
  const [qr, setQr] = useState('')
  const [nfc, setNfc] = useState('')
  const [tid, setTid] = useState('')
  const [epc, setEpc] = useState('')
  const [challenge, setChallenge] = useState('')
  const [response, setResponse] = useState('')
  const ready = qr.trim() && nfc.trim() && tid.trim() && challenge.trim() && response.trim()
  return (
    <form
      aria-label={t('plates.bind')}
      className="grid gap-3 rounded-xl border border-line bg-surface p-4"
      onSubmit={(e) => {
        e.preventDefault()
        bind.mutate(
          {
            id: order.id,
            body: {
              qr: qr.trim(),
              nfc_url: nfc.trim(),
              uhf: {
                tid: tid.trim(),
                epc: epc.trim(),
                challenge: challenge.trim(),
                response: response.trim(),
              },
            },
          },
          {
            onSuccess: () => {
              toast.success(t('plates.bound'))
              onDone()
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          },
        )
      }}
    >
      <h3 className="m-0 text-base font-semibold">
        {t('plates.bind')} · {order.order_no}
      </h3>
      <p className="m-0 text-sm text-muted">{t('plates.bindHelp')}</p>
      <TextField label={t('plates.qr')} value={qr} onChange={(e) => setQr(e.target.value)} />
      <TextField label={t('plates.nfc')} value={nfc} onChange={(e) => setNfc(e.target.value)} />
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField
          label={t('plates.uhfTid')}
          value={tid}
          onChange={(e) => setTid(e.target.value)}
        />
        <TextField
          label={t('plates.uhfEpc')}
          value={epc}
          onChange={(e) => setEpc(e.target.value)}
        />
        <TextField
          label={t('plates.uhfChallenge')}
          value={challenge}
          onChange={(e) => setChallenge(e.target.value)}
        />
        <TextField
          label={t('plates.uhfResponse')}
          value={response}
          onChange={(e) => setResponse(e.target.value)}
        />
      </div>
      <div className="flex gap-2">
        <Button type="submit" className="min-h-11" disabled={!ready || bind.isPending}>
          {t('plates.bind')}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>
          {t('common:action.cancel')}
        </Button>
      </div>
    </form>
  )
}

function Orders() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const apiError = useApiError()
  const { order: makeOrder, fit } = usePlateActions()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [regNo, setRegNo] = useState('')
  const [binding, setBinding] = useState<PlateOrder | null>(null)
  const [fitting, setFitting] = useState<PlateOrder | null>(null)
  const [result, setResult] = useState<PlateCheck | null>(null)
  const q = usePlateOrders({ status }, page)
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const columns = orderCol.columns([
    orderCol.display({
      id: 'order',
      header: t('plates.cols.order'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.order_no}</span>,
    }),
    orderCol.display({
      id: 'registration',
      header: t('plates.cols.registration'),
      cell: ({ row }) => row.original.registration_no,
    }),
    orderCol.display({
      id: 'status',
      header: t('plates.cols.status'),
      cell: ({ row }) => (
        <StatusChip variant={STATUS_VARIANT[row.original.status] ?? 'neutral'}>
          {t(`plates.status.${row.original.status}`)}
        </StatusChip>
      ),
    }),
    orderCol.display({
      id: 'nfc',
      header: t('plates.cols.nfc'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.nfc_uid}</span>,
    }),
    orderCol.display({
      id: 'uhf',
      header: t('plates.cols.uhf'),
      cell: ({ row }) => <span className="font-mono text-[12.5px]">{row.original.uhf_uid}</span>,
    }),
    orderCol.display({
      id: 'fitted',
      header: t('plates.cols.fitted'),
      cell: ({ row }) => (row.original.fitted_at ? formatDate(row.original.fitted_at, lang) : '—'),
    }),
    orderCol.display({
      id: 'actions',
      header: '',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-2">
          {row.original.has_print ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => void plateOrderSheet(row.original.id)}
            >
              {t('plates.print')}
            </Button>
          ) : null}
          {row.original.status === 'ORDERED' ? (
            <Button size="sm" onClick={() => setBinding(row.original)}>
              {t('plates.bind')}
            </Button>
          ) : null}
          {row.original.status === 'BOUND' ? (
            <Button size="sm" onClick={() => setFitting(row.original)}>
              {t('plates.fit')}
            </Button>
          ) : null}
        </div>
      ),
    }),
  ])
  return (
    <div className="grid gap-4">
      <form
        aria-label={t('plates.orderNew')}
        className="flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault()
          makeOrder.mutate(regNo.trim(), {
            onSuccess: () => {
              toast.success(t('plates.ordered'))
              setRegNo('')
            },
            onError: (error: unknown) => toast.error(apiError(error)),
          })
        }}
      >
        <TextField
          label={t('plates.registrationNo')}
          value={regNo}
          onChange={(e) => setRegNo(e.target.value)}
        />
        <Button
          type="submit"
          className="min-h-11"
          disabled={regNo.trim() === '' || makeOrder.isPending}
        >
          {t('plates.orderNew')}
        </Button>
        <Field label={t('plates.cols.status')}>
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
              <option value="">{t('plates.any')}</option>
              {['ORDERED', 'BOUND', 'FITTED', 'CANCELLED'].map((s) => (
                <option key={s} value={s}>
                  {t(`plates.status.${s}`)}
                </option>
              ))}
            </select>
          )}
        </Field>
      </form>
      {binding ? <BindForm order={binding} onDone={() => setBinding(null)} /> : null}
      {fitting ? (
        <div className="grid gap-3">
          <CheckForm
            label={`${t('plates.fit')} · ${fitting.order_no}`}
            withPhoto
            run={({ qr, nfc, chassis, photo }) =>
              fit.mutateAsync({
                id: fitting.id,
                body: { qr, nfc_url: nfc, chassis_url: chassis, photo },
              })
            }
            onResult={(check) => {
              setResult(check)
              if (check.ok) {
                toast.success(t('plates.fitted'))
                setFitting(null)
              }
            }}
          />
          <Button variant="outline" className="min-h-11 w-fit" onClick={() => setFitting(null)}>
            {t('common:action.cancel')}
          </Button>
        </div>
      ) : null}
      {result ? <PlateResult check={result} /> : null}
      <DataTable
        data={q.data?.results ?? []}
        columns={columns}
        getRowId={(r) => r.id}
        caption={t('plates.tab')}
        isLoading={q.isPending}
        page={page}
        pageSize={PAGE_SIZE}
        total={q.data?.count}
        onPageChange={setPage}
        emptyTitle={t('plates.none')}
      />
    </div>
  )
}

function OldPlates() {
  const { t } = useTranslation('tags')
  const lang = useLang()
  const [due, setDue] = useState(false)
  const q = useOldPlates(due)
  if (q.isError) return <ErrorState onRetry={() => void q.refetch()} />
  const columns = oldCol.columns([
    oldCol.display({
      id: 'registration',
      header: t('plates.cols.registration'),
      cell: ({ row }) => row.original.registration_no,
    }),
    oldCol.display({
      id: 'plate',
      header: t('plates.cols.plate'),
      cell: ({ row }) => row.original.plate_no_bn,
    }),
    oldCol.display({
      id: 'owner',
      header: t('plates.cols.owner'),
      cell: ({ row }) => row.original.owner_name,
    }),
    oldCol.display({
      id: 'zone',
      header: t('plates.cols.zone'),
      cell: ({ row }) => row.original.zone,
    }),
    oldCol.display({
      id: 'since',
      header: t('plates.cols.since'),
      cell: ({ row }) => formatDate(row.original.first_registered_on, lang),
    }),
    oldCol.display({
      id: 'due',
      header: t('plates.cols.due'),
      cell: ({ row }) => (row.original.due ? t('plates.dueYes') : '—'),
    }),
  ])
  return (
    <div className="grid gap-3">
      <h2 className="m-0 text-base font-semibold">{t('plates.oldTitle')}</h2>
      <p className="m-0 text-sm text-muted">{t('plates.oldHelp')}</p>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={due} onChange={(e) => setDue(e.target.checked)} />
        {t('plates.dueOnly')}
      </label>
      <DataTable
        data={q.data ?? []}
        columns={columns}
        getRowId={(r) => r.id}
        caption={t('plates.oldTitle')}
        isLoading={q.isPending}
        emptyTitle={t('plates.oldNone')}
      />
    </div>
  )
}

/** The smart plate desk (X13.3): order a plate's tags, bind them when the plate arrives, run the
 * three-way check when it is fitted, check any plate, and see the old plates. */
export function PlatesTab() {
  const { t } = useTranslation('tags')
  const { check } = usePlateActions()
  const [result, setResult] = useState<PlateCheck | null>(null)
  return (
    <div className="grid gap-6">
      <Can perm="tags.plate_desk">
        <Orders />
      </Can>
      <Can perm="tags.verify">
        <div className="grid gap-3">
          <CheckForm
            label={t('plates.checkTitle')}
            run={({ qr, nfc, chassis }) =>
              check.mutateAsync({ qr, nfc_url: nfc, chassis_url: chassis })
            }
            onResult={setResult}
          />
          {result ? <PlateResult check={result} /> : null}
        </div>
      </Can>
      <Can perm="tags.plate_desk">
        <OldPlates />
      </Can>
    </div>
  )
}
