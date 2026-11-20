import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Button } from '@/shared/components/ui/button'
import { formatDate, pickLang, toBnDigits } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { useVehicle, useVehicleActions } from '../api/vehicleApi'
import { AssignDriverDialog } from '../components/AssignDriverDialog'
import { AssignGarageDialog } from '../components/AssignGarageDialog'
import { PhotoGrid } from '../components/PhotoGrid'
import type { VehicleDetail } from '../types'

function Row({ label, value }: { label: string; value: string | number | null | undefined }) {
  if (value === null || value === undefined || value === '') return null
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="m-0">{value}</dd>
    </div>
  )
}

function Detail({ vehicle }: { vehicle: VehicleDetail }) {
  const { t } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const actions = useVehicleActions(vehicle.id)
  const [driverOpen, setDriverOpen] = useState(false)
  const [garageOpen, setGarageOpen] = useState(false)
  const [ending, setEnding] = useState<string | null>(null)
  const digits = (v: string | number) => (lang === 'bn' ? toBnDigits(String(v)) : String(v))

  return (
    <div className="grid gap-4">
      <PageHeader
        title={vehicle.chassis_no}
        subtitle={vehicle.model_name || vehicle.manufacturer_name_text}
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/vehicles">{t('detail.back')}</Link>
            </Button>
            <Can perm="vehicle.manage">
              <Button asChild>
                <Link to={`/vehicles/${vehicle.id}/edit`}>{t('detail.edit')}</Link>
              </Button>
            </Can>
          </>
        }
      />
      <section
        aria-label={t('detail.title')}
        className="grid gap-4 rounded-xl border border-line bg-surface p-4 lg:grid-cols-3"
      >
        <dl className="m-0 grid gap-3 sm:grid-cols-2 lg:col-span-2">
          <Row label={t('detail.chassis')} value={vehicle.chassis_no} />
          <Row label={t('detail.motor')} value={vehicle.motor_no} />
          <Row label={t('detail.controller')} value={vehicle.controller_no} />
          <Row label={t('detail.capacity')} value={digits(vehicle.passenger_capacity)} />
          <Row label={t('detail.colour')} value={vehicle.body_colour} />
          <Row
            label={t('detail.year')}
            value={vehicle.manufacture_year ? digits(vehicle.manufacture_year) : ''}
          />
          <Row label={t('detail.insurance')} value={vehicle.insurance_policy_no} />
          <Row
            label={t('detail.battery')}
            value={[
              vehicle.battery_type,
              vehicle.battery_count ? digits(vehicle.battery_count) : '',
            ]
              .filter(Boolean)
              .join(' × ')}
          />
          <Row label={t('detail.zone')} value={vehicle.op_zone_code} />
        </dl>
        <div className="grid content-start gap-2">
          <StatusChip variant="neutral">{t(`vehicles.status.${vehicle.status}`)}</StatusChip>
          <h3 className="m-0 text-sm font-semibold">{t('detail.owner')}</h3>
          {vehicle.owner ? (
            <p className="m-0">
              <Link to={`/persons/${vehicle.owner.person_id}`} className="font-semibold">
                {pickLang(vehicle.owner as unknown as Record<string, unknown>, 'name', lang)}
              </Link>{' '}
              <span dir="ltr" className="font-mono text-xs text-muted">
                {digits(vehicle.owner.nid_masked)}
              </span>
              <br />
              <span className="text-xs text-muted">
                {vehicle.owner.owner_no ? `${digits(vehicle.owner.owner_no)} · ` : ''}
                {t('detail.since', { date: formatDate(vehicle.owner.since, lang) })}
              </span>
            </p>
          ) : null}
        </div>
      </section>

      <section
        aria-label={t('detail.garage')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="m-0 text-sm font-semibold">{t('detail.garage')}</h3>
          <Can perm="vehicle.manage">
            <Button size="sm" variant="outline" onClick={() => setGarageOpen(true)}>
              {t('detail.assignGarage')}
            </Button>
          </Can>
        </div>
        {vehicle.garage ? (
          <p className="m-0">
            <strong>{digits(vehicle.garage.garage_no)}</strong> ·{' '}
            {pickLang(vehicle.garage as unknown as Record<string, unknown>, 'name', lang)} ·{' '}
            {t('detail.ward', { n: digits(vehicle.garage.ward_number) })}
            {vehicle.garage.owner_is_vehicle_owner ? (
              <>
                {' '}
                <StatusChip variant="good">{t('detail.ownerIsGarageOwner')}</StatusChip>
              </>
            ) : null}
          </p>
        ) : (
          <p className="m-0 text-sm text-muted">{t('detail.noGarage')}</p>
        )}
      </section>

      <section
        aria-label={t('detail.drivers')}
        className="grid gap-2 rounded-xl border border-line bg-surface p-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="m-0 text-sm font-semibold">{t('detail.drivers')}</h3>
          <Can perm="vehicle.manage">
            <Button size="sm" variant="outline" onClick={() => setDriverOpen(true)}>
              {t('detail.assignDriver')}
            </Button>
          </Can>
        </div>
        {vehicle.drivers.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('detail.noDrivers')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-2 p-0">
            {vehicle.drivers.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-3">
                <StatusChip variant="neutral">{t(`shift.${d.shift}`)}</StatusChip>
                <Link to={`/persons/${d.person_id}`} className="font-semibold">
                  {pickLang(d as unknown as Record<string, unknown>, 'name', lang)}
                </Link>
                <span className="text-xs text-muted">{d.driver_no ? digits(d.driver_no) : ''}</span>
                <Can perm="vehicle.manage">
                  <Button
                    size="sm"
                    variant="ghost"
                    className="ms-auto"
                    onClick={() => setEnding(d.id)}
                  >
                    {t('detail.endAssignment')}
                  </Button>
                </Can>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label={t('detail.photos')} className="grid gap-2">
        <h3 className="m-0 text-sm font-semibold">{t('detail.photos')}</h3>
        <PhotoGrid vehicleId={vehicle.id} photos={vehicle.photos} />
      </section>

      <AssignDriverDialog
        vehicleId={vehicle.id}
        open={driverOpen}
        onClose={() => setDriverOpen(false)}
      />
      <AssignGarageDialog
        vehicleId={vehicle.id}
        open={garageOpen}
        onClose={() => setGarageOpen(false)}
      />
      {ending ? (
        <ConfirmDialog
          open
          requireReason
          title={t('assign.endTitle')}
          confirmLabel={t('assign.endConfirm')}
          onCancel={() => setEnding(null)}
          onConfirm={(reason) => {
            const assignment = ending
            setEnding(null)
            actions.endAssignment
              .mutateAsync({ assignment, reason })
              .then(() => toast.success(t('assign.ended')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
    </div>
  )
}

export default function VehicleDetailPage() {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useVehicle(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  return <Detail vehicle={q.data} />
}
