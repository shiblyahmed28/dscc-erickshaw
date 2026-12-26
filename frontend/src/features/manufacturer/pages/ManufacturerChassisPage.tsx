import { useState } from 'react'
import { formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { selectClass, TextField } from '@/features/iam/components/fields'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { EmptyState } from '@/shared/components/EmptyState'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pager } from '@/shared/components/Pager'
import { Button } from '@/shared/components/ui/button'
import { uploadFile } from '@/shared/files/upload'
import {
  type Approval,
  PHOTO_VIEWS,
  type PhotoView,
  type PortalChassis,
  useAddPhoto,
  downloadInvoice,
  useDeleteChassis,
  usePortalChassis,
  useSubmit,
} from '../api/portalApi'
import { PhotoThumb } from '@/features/chassis/components/PhotoThumb'
import { ChassisDialog } from '../components/ChassisDialog'
import { LicenceBanner } from '../components/LicenceBanner'
import { SaleDialog } from '../components/SaleDialog'

const STATUSES: Approval[] = ['DRAFT', 'RETURNED', 'SUBMITTED', 'VERIFIED', 'APPROVED', 'REJECTED']
const EDITABLE: Approval[] = ['DRAFT', 'RETURNED']

function Photos({ c }: { c: PortalChassis }) {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const add = useAddPhoto()
  const have = new Map(c.photos.map((p) => [p.view, p.file]))
  const pick = (view: PhotoView, file: File | undefined) => {
    if (!file) return
    void uploadFile({ file, purpose: 'VEHICLE_PHOTO' })
      .then((u) => add.mutateAsync({ id: c.id, view, file: u.id }))
      .then(() => toast.success(t('chassis.photoSaved')))
      .catch((e: unknown) => toast.error(apiError(e)))
  }
  const editable = EDITABLE.includes(c.approval_status)
  return (
    <ul className="m-0 flex list-none flex-wrap gap-2 p-0 text-sm">
      {PHOTO_VIEWS.map((v) => (
        <li key={v} className="rounded-xl border border-line px-2 py-1">
          <span className="inline-flex items-center gap-2">
            {have.has(v) ? (
              <PhotoThumb
                fileId={have.get(v) as string}
                alt={t(`photo.${v}`)}
                className="size-10 rounded-md object-cover"
              />
            ) : null}
            {t(`photo.${v}`)}
          </span>
          {editable ? (
            <input
              type="file"
              accept="image/jpeg,image/png"
              aria-label={`${t('chassis.uploadPhoto')}: ${t(`photo.${v}`)}`}
              className="ms-2 max-w-48"
              onChange={(e) => pick(v, e.target.files?.[0])}
            />
          ) : null}
        </li>
      ))}
    </ul>
  )
}

/** An approved chassis: record its sale, make a new code, print the invoice again. */
function Sale({ c }: { c: PortalChassis }) {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const [dialog, setDialog] = useState<'record' | 'code' | null>(null)
  const sale = c.sales.find((s) => s.is_current)
  const open = c.status === 'AVAILABLE' && !c.frozen
  return (
    <div className="grid gap-2">
      {sale ? (
        <p className="m-0 text-sm" data-testid="sale">
          {t('sale.recorded', { invoice: sale.invoice_no, dealer: sale.dealer_name })} ·{' '}
          {t(sale.method === 'CODE' ? 'sale.byCode' : 'sale.byNid')}
          {sale.buyer_nid ? <span dir="ltr"> · {sale.buyer_nid}</span> : null}
        </p>
      ) : null}
      <Can perm="manufacturer.sales">
        <div className="flex flex-wrap gap-2">
          {open ? (
            <Button size="sm" className="min-h-11" onClick={() => setDialog('record')}>
              {sale ? t('sale.recordAgain') : t('sale.record')}
            </Button>
          ) : null}
          {open && sale?.method === 'CODE' ? (
            <Button
              size="sm"
              variant="outline"
              className="min-h-11"
              onClick={() => setDialog('code')}
            >
              {t('sale.newCode')}
            </Button>
          ) : null}
          {sale ? (
            <Button
              size="sm"
              variant="outline"
              className="min-h-11"
              onClick={() =>
                void downloadInvoice(c.id, `invoice-${sale.invoice_no}.pdf`).catch((e: unknown) =>
                  toast.error(apiError(e)),
                )
              }
            >
              {t('sale.reprint')}
            </Button>
          ) : null}
        </div>
      </Can>
      {dialog ? (
        <SaleDialog chassis={c} newCode={dialog === 'code'} onClose={() => setDialog(null)} />
      ) : null}
    </div>
  )
}

function Row({ c, onEdit }: { c: PortalChassis; onEdit: (c: PortalChassis) => void }) {
  const { t } = useTranslation('manufacturer')
  const apiError = useApiError()
  const del = useDeleteChassis()
  const submit = useSubmit()
  const [confirm, setConfirm] = useState(false)
  const lang = useLang()
  const editable = EDITABLE.includes(c.approval_status)
  return (
    <li className="grid gap-2 rounded-2xl border border-line bg-surface p-4" data-testid="chassis">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="font-mono">{c.chassis_no}</strong>
        <span className="rounded-full bg-soft px-3 py-1 text-sm">
          {t(`status.${c.approval_status}`)}
        </span>
      </div>
      <p className="m-0 text-sm">
        {c.motor_no} · {c.model || '—'} ·{' '}
        {c.seat_capacity == null ? '—' : formatNumber(c.seat_capacity, lang)} {t('chassis.seats')}
      </p>
      {c.review_note && (c.approval_status === 'RETURNED' || c.approval_status === 'REJECTED') ? (
        <p className="m-0 text-sm text-warn" data-testid="review-note">
          {t('chassis.reviewNote')}: {c.review_note}
        </p>
      ) : null}
      {c.missing.length > 0 ? (
        <p className="m-0 text-sm text-warn" data-testid="missing">
          {t('chassis.missing')}:{' '}
          {c.missing
            .map((m) => t(`chassis.missingField.${m.replaceAll(' ', '_')}`, { defaultValue: m }))
            .join(', ')}
        </p>
      ) : null}
      {c.frozen ? (
        <p role="status" className="m-0 text-sm text-bad" data-testid="frozen">
          {t('chassis.frozen')}
        </p>
      ) : null}
      <Photos c={c} />
      {c.approval_status === 'APPROVED' ? <Sale c={c} /> : null}
      {editable ? (
        <Can perm="manufacturer.chassis_manage">
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" className="min-h-11" onClick={() => onEdit(c)}>
              {t('chassis.edit')}
            </Button>
            <Button
              size="sm"
              className="min-h-11"
              disabled={c.missing.length > 0 || submit.isPending}
              onClick={() =>
                void submit
                  .mutateAsync({ chassis: [c.id] })
                  .then(() => toast.success(t('chassis.submitted')))
                  .catch((e: unknown) => toast.error(apiError(e)))
              }
            >
              {t('chassis.submit')}
            </Button>
            {c.approval_status === 'DRAFT' ? (
              <Button
                size="sm"
                variant="outline"
                className="min-h-11"
                onClick={() => setConfirm(true)}
              >
                {t('chassis.delete')}
              </Button>
            ) : null}
          </div>
        </Can>
      ) : null}
      <ConfirmDialog
        open={confirm}
        destructive
        onCancel={() => setConfirm(false)}
        title={t('chassis.deleteTitle')}
        description={t('chassis.deleteBody', { no: c.chassis_no })}
        confirmLabel={t('chassis.delete')}
        onConfirm={() => {
          setConfirm(false)
          void del
            .mutateAsync(c.id)
            .then(() => toast.success(t('chassis.deleted')))
            .catch((e: unknown) => toast.error(apiError(e)))
        }}
      />
    </li>
  )
}

/** The manufacturer's chassis: drafts to complete and submit, and where the others stand. */
export default function ManufacturerChassisPage() {
  const { t } = useTranslation('manufacturer')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const list = usePortalChassis(status, search, page)
  const [editing, setEditing] = useState<PortalChassis | 'new' | null>(null)
  if (list.isPending) return <LoadingState />
  if (list.isError) return <ErrorState onRetry={() => void list.refetch()} />
  return (
    <div className="grid gap-4">
      <PageHeader
        title={t('chassis.title')}
        subtitle={t('chassis.subtitle')}
        actions={
          <Can perm="manufacturer.chassis_manage">
            <Button className="min-h-11" onClick={() => setEditing('new')}>
              {t('chassis.add')}
            </Button>
          </Can>
        }
      />
      <LicenceBanner />
      <div className="grid max-w-2xl gap-3 sm:grid-cols-2">
        <label className="grid content-start gap-1 text-sm">
          {t('chassis.filter')}
          <select
            className={selectClass}
            value={status}
            onChange={(e) => {
              setStatus(e.target.value)
              setPage(1)
            }}
          >
            <option value="">{t('chassis.all')}</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {t(`status.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <TextField
          label={t('chassis.search')}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
      </div>
      {list.data.results.length === 0 ? (
        <EmptyState title={t('chassis.empty')} />
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0">
          {list.data.results.map((c) => (
            <Row key={c.id} c={c} onEdit={setEditing} />
          ))}
        </ul>
      )}
      <Pager total={list.data.count} page={page} onPageChange={setPage} />
      {editing ? (
        <ChassisDialog
          {...(editing === 'new' ? {} : { chassis: editing })}
          onClose={() => setEditing(null)}
        />
      ) : null}
    </div>
  )
}
