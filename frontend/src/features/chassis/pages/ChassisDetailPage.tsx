import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { Button } from '@/shared/components/ui/button'
import { FileUpload } from '@/shared/files/FileUpload'
import { formatDate, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useChassis, useChassisActions } from '../api/chassisApi'
import { ChassisFormDialog } from '../components/ChassisFormDialog'
import { PhotoThumb } from '../components/PhotoThumb'
import { ChassisStatusChip } from '../components/ChassisStatusChip'
import { CHASSIS_PHOTO_VIEWS, type ChassisPhotoView } from '../types'

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5">
      <dt className="text-[12.5px] text-muted">{label}</dt>
      <dd className="m-0 font-medium">{children || '—'}</dd>
    </div>
  )
}

/** One chassis record: details, initial battery, photos, and block / unblock / delete. */
export default function ChassisDetailPage() {
  const { id } = useParams()
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const navigate = useNavigate()
  const apiError = useApiError()
  const q = useChassis(id)
  const actions = useChassisActions(id ?? '')
  const [editing, setEditing] = useState(false)
  const [blocking, setBlocking] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [unfreezing, setUnfreezing] = useState(false)

  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data) {
    return <ErrorState message={apiError(q.error)} onRetry={() => void q.refetch()} />
  }
  const c = q.data
  const n = (v: number | null) => (v === null ? '' : formatNumber(v, lang).replace(/,/g, ''))
  const photos = new Map(c.photos.map((p) => [p.view, p]))
  const b = c.battery

  const attach = async (view: ChassisPhotoView, file: string) => {
    try {
      await actions.setPhoto.mutateAsync({ view, file })
      toast.success(t('photo.saved'))
    } catch (e) {
      toast.error(apiError(e))
    }
  }

  return (
    <div className="grid gap-4">
      <PageHeader
        title={c.chassis_no}
        subtitle={pickLang(c as unknown as Record<string, unknown>, 'manufacturer_name', lang)}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <ChassisStatusChip status={c.status} frozen={c.frozen} />
            <Can perm="chassis.manage">
              <Button variant="outline" onClick={() => setEditing(true)}>
                {c.locked ? t('chassis.editRemarks') : t('chassis.edit')}
              </Button>
              {c.status === 'AVAILABLE' ? (
                <Button variant="outline" onClick={() => setBlocking(true)}>
                  {t('chassis.block')}
                </Button>
              ) : null}
              {c.status === 'BLOCKED' ? (
                <Button
                  variant="outline"
                  onClick={() =>
                    actions.unblock.mutate(undefined, {
                      onSuccess: () => toast.success(t('chassis.unblocked')),
                      onError: (e) => toast.error(apiError(e)),
                    })
                  }
                >
                  {t('chassis.unblock')}
                </Button>
              ) : null}
              {c.status === 'AVAILABLE' ? (
                <Button variant="ghost" onClick={() => setDeleting(true)}>
                  {t('chassis.delete')}
                </Button>
              ) : null}
            </Can>
          </div>
        }
      />
      <p className="m-0 text-sm">
        <Link to="/settings/chassis">{t('chassis.back')}</Link>
      </p>
      {c.frozen ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-bad/40 bg-bad/10 p-3 text-sm"
        >
          <span>
            {t('chassis.frozenBecause', {
              reason: t(`chassis.freezeReason.${c.freeze_reason}`),
              on: c.frozen_at ? formatDate(c.frozen_at, lang) : '',
            })}
          </span>
          <Can perm="chassis.unfreeze">
            <Button variant="outline" className="min-h-11" onClick={() => setUnfreezing(true)}>
              {t('chassis.unfreeze')}
            </Button>
          </Can>
        </div>
      ) : null}
      {c.status === 'BLOCKED' ? (
        <p role="status" className="m-0 rounded-md border border-bad/40 bg-bad/10 p-3 text-sm">
          {t('chassis.blockedBecause', { reason: c.blocked_reason })}
        </p>
      ) : null}
      {c.locked ? (
        <p role="status" className="m-0 rounded-md border border-line bg-soft p-3 text-sm">
          {t('chassis.lockedHint')}
          {c.used_by_vehicle ? (
            <>
              {' '}
              <Can perm="page.vehicles">
                <Link to={`/vehicles/${c.used_by_vehicle}`}>{t('chassis.openVehicle')}</Link>
              </Can>
            </>
          ) : null}
        </p>
      ) : null}
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('chassis.details')}</h2>
        <dl className="m-0 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Row label={t('chassis.chassisNo')}>
            <span dir="ltr" className="font-mono">
              {c.chassis_no}
            </span>
          </Row>
          <Row label={t('chassis.motorNo')}>
            <span dir="ltr" className="font-mono">
              {c.motor_no}
            </span>
          </Row>
          <Row label={t('chassis.controllerNo')}>
            <span dir="ltr" className="font-mono">
              {c.controller_no}
            </span>
          </Row>
          <Row label={t('chassis.speedometerNo')}>
            <span dir="ltr" className="font-mono">
              {c.speedometer_no}
            </span>
          </Row>
          <Row label={t('chassis.model')}>{c.model}</Row>
          <Row label={t('chassis.year')}>{n(c.manufacture_year)}</Row>
          <Row label={t('chassis.colour')}>{c.colour}</Row>
          <Row label={t('chassis.seats')}>{n(c.seat_capacity)}</Row>
          <Row label={t('chassis.bodyType')}>{c.body_type}</Row>
          <Row label={t('chassis.size')}>
            {c.length_mm || c.width_mm || c.height_mm
              ? [c.length_mm, c.width_mm, c.height_mm].map((v) => n(v) || '–').join(' × ')
              : ''}
          </Row>
          <Row label={t('chassis.remarks')}>{c.remarks}</Row>
          <Row label={t('chassis.added')}>{formatDate(c.created_at, lang)}</Row>
        </dl>
      </section>
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('chassis.initialBattery')}</h2>
        {b ? (
          <dl className="m-0 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Row label={t('battery.type')}>{t(`battery.types.${b.type}`)}</Row>
            <Row label={t('battery.count')}>{n(b.count)}</Row>
            <Row label={t('battery.capacity')}>{b.capacity_ah ?? ''}</Row>
            <Row label={t('battery.voltage')}>{b.voltage_v ?? ''}</Row>
            <Row label={t('battery.brand')}>{b.brand}</Row>
            <Row label={t('battery.serial')}>{b.serial_no}</Row>
            <Row label={t('battery.purchaseDate')}>
              {b.purchase_date ? formatDate(b.purchase_date, lang) : ''}
            </Row>
            <Row label={t('battery.weight')}>{b.weight_kg ?? ''}</Row>
          </dl>
        ) : (
          <p className="m-0 text-sm text-muted">{t('chassis.noBattery')}</p>
        )}
      </section>
      <section className="grid gap-3 rounded-xl border border-line bg-surface p-4">
        <h2 className="m-0 text-base font-semibold">{t('chassis.sales')}</h2>
        {c.sales.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('chassis.noSales')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0 text-sm" aria-label={t('chassis.sales')}>
            {c.sales.map((s) => (
              <li key={s.id} className="flex flex-wrap gap-2">
                <strong>{s.invoice_no}</strong>
                <span>{formatDate(s.sold_on, lang)}</span>
                <span>{s.dealer_name}</span>
                <span>{t(`chassis.saleMethod.${s.method}`)}</span>
                {s.buyer_nid ? <span dir="ltr">{s.buyer_nid}</span> : null}
                {s.is_current ? null : (
                  <span className="text-muted">{t('chassis.saleReplaced')}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="grid gap-3">
        <h2 className="m-0 text-base font-semibold">{t('chassis.photos')}</h2>
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3">
          {CHASSIS_PHOTO_VIEWS.map((view) => {
            const photo = photos.get(view)
            return (
              <li
                key={view}
                data-testid={`chassis-photo-${view}`}
                className="grid gap-2 rounded-xl border border-line bg-surface p-3"
              >
                <span className="text-sm font-semibold">{t(`chassis.photoViews.${view}`)}</span>
                {photo ? (
                  <PhotoThumb fileId={photo.file} alt={t(`chassis.photoViews.${view}`)} />
                ) : (
                  <p className="m-0 grid h-32 place-items-center rounded-md border border-dashed border-line text-sm text-muted">
                    {t('photo.missing')}
                  </p>
                )}
                {!c.locked ? (
                  <Can perm="chassis.manage">
                    <FileUpload
                      purpose="VEHICLE_PHOTO"
                      onUploaded={(f) => void attach(view, f.id)}
                    />
                  </Can>
                ) : null}
              </li>
            )
          })}
        </ul>
      </section>
      {editing ? <ChassisFormDialog chassis={c} onClose={() => setEditing(false)} /> : null}
      {blocking ? (
        <ConfirmDialog
          open
          requireReason
          title={t('chassis.block')}
          confirmLabel={t('chassis.block')}
          onCancel={() => setBlocking(false)}
          onConfirm={(reason) => {
            setBlocking(false)
            actions.block.mutate(reason, {
              onSuccess: () => toast.success(t('chassis.blocked')),
              onError: (e) => toast.error(apiError(e)),
            })
          }}
        />
      ) : null}
      {unfreezing ? (
        <ConfirmDialog
          open
          requireReason
          title={t('chassis.unfreeze')}
          confirmLabel={t('chassis.unfreeze')}
          onCancel={() => setUnfreezing(false)}
          onConfirm={(reason) => {
            setUnfreezing(false)
            actions.unfreeze.mutate(reason, {
              onSuccess: () => toast.success(t('chassis.unfrozen')),
              onError: (e) => toast.error(apiError(e)),
            })
          }}
        />
      ) : null}
      {deleting ? (
        <ConfirmDialog
          open
          title={t('chassis.delete')}
          confirmLabel={t('chassis.delete')}
          onCancel={() => setDeleting(false)}
          onConfirm={() => {
            setDeleting(false)
            actions.remove.mutate(undefined, {
              onSuccess: () => {
                toast.success(t('chassis.deleted'))
                void navigate('/settings/chassis')
              },
              onError: (e) => toast.error(apiError(e)),
            })
          }}
        />
      ) : null}
    </div>
  )
}
