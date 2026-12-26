import { EnforcementHistory } from '@/features/enforcement/components/EnforcementHistory'
import { FileCaseButton } from '@/features/enforcement/components/FileCaseButton'
import { RoadsideChipCheck } from '@/features/tags/components/RoadsideChipCheck'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CircleMarker } from 'react-leaflet'
import { Link, useParams } from 'react-router'
import { toast } from 'sonner'
import { RecordLink } from '@/shared/auth/RecordLink'
import { useApiError } from '@/shared/api/useApiError'
import { Can } from '@/shared/auth/Can'
import { useAccess } from '@/shared/auth/useAccess'
import { ConfirmDialog } from '@/shared/components/ConfirmDialog'
import { ErrorState } from '@/shared/components/ErrorState'
import { LoadingState } from '@/shared/components/LoadingState'
import { PageHeader } from '@/shared/components/PageHeader'
import { StatusChip } from '@/shared/components/StatusChip'
import { Timeline } from '@/shared/components/Timeline'
import { Button } from '@/shared/components/ui/button'
import { ZoneSwatch } from '@/shared/components/ZoneSwatch'
import { formatDate, formatNumber, pickLang } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import { BaseMap } from '@/shared/map/BaseMap'
import { useVehicleActions } from '@/features/vehicles/api/vehicleApi'
import { AssignDriverDialog } from '@/features/vehicles/components/AssignDriverDialog'
import { AssignGarageDialog } from '@/features/vehicles/components/AssignGarageDialog'
import { ProfileDocuments } from '@/features/profiles/components/ProfileDocuments'
import { BatteryHistory } from '@/features/chassis/components/BatteryHistory'
import { DocumentGallery } from '@/shared/files/DocumentGallery'
import { ConsentList } from '@/features/ride/components/ConsentList'
import { PhotoGrid } from '@/features/vehicles/components/PhotoGrid'
import type { VehiclePhoto } from '@/features/vehicles/types'
import { useTimeline, useVehicleProfile } from '../api/profileApi'
import { VehicleRegistration } from '@/features/registration/components/VehicleRegistration'
import { VehicleFitness } from '@/features/fitness/components/VehicleFitness'
import { DuesBlock } from '@/features/finance/components/DuesBlock'
import type { DuesBlockData } from '@/features/finance/types'
import { Field, PrintStamp, Section } from '../components/parts'
import { PersonFacts } from '../components/PersonFacts'
import type { VehicleProfile } from '../types'

const rec = (o: unknown) => o as Record<string, unknown>

function History({ id }: { id: string }) {
  const { t } = useTranslation('profiles')
  const q = useTimeline({ kind: 'vehicle', id })
  return (
    <Section title={t('sections.history')}>
      {q.isLoading ? (
        <LoadingState />
      ) : (
        <Timeline
          items={q.data?.pages.flatMap((p) => p.items) ?? []}
          hasMore={!!q.hasNextPage}
          loadingMore={q.isFetchingNextPage}
          onLoadMore={() => void q.fetchNextPage()}
        />
      )}
    </Section>
  )
}

function Profile({ profile }: { profile: VehicleProfile }) {
  const { t } = useTranslation('profiles')
  const { t: ta } = useTranslation('applications')
  const { t: tf } = useTranslation('fleet')
  const lang = useLang()
  const apiError = useApiError()
  const v = profile.vehicle
  const actions = useVehicleActions(v.id)
  const access = useAccess()
  const [driverOpen, setDriverOpen] = useState(false)
  const [garageOpen, setGarageOpen] = useState(false)
  const [ending, setEnding] = useState<string | null>(null)
  const n = (x: number) => formatNumber(x, lang)
  const owner = profile.owner
  const garage = profile.garage
  const ownerIsDriver = profile.drivers.some((d) => d.driver_is_owner)

  return (
    <div className="grid gap-4">
      <PageHeader
        title={v.chassis_no}
        subtitle={v.model_name || v.manufacturer_name_text}
        actions={
          <>
            <Button asChild variant="outline" className="print:hidden">
              <Link to="/vehicles">{tf('detail.back')}</Link>
            </Button>
            <FileCaseButton subject="VEHICLE" id={v.id} />
            <RoadsideChipCheck vehicleId={v.id} />
            <Can perm="vehicle.manage">
              <Button asChild className="print:hidden">
                <Link to={`/vehicles/${v.id}/edit`}>{tf('detail.edit')}</Link>
              </Button>
            </Can>
            <Button variant="outline" className="print:hidden" onClick={() => window.print()}>
              {t('print.button')}
            </Button>
          </>
        }
      />
      <PrintStamp />
      <div className="flex flex-wrap items-center gap-2">
        <StatusChip
          variant={
            profile.eligibility.status === 'NOT_REGISTERED'
              ? 'neutral'
              : profile.eligibility.status === 'VALID'
                ? 'good'
                : 'critical'
          }
        >
          {t(`eligibility.${profile.eligibility.status}`, profile.eligibility.status)}
        </StatusChip>
        <StatusChip variant="neutral">{tf(`vehicles.status.${v.status}`)}</StatusChip>
        {v.op_zone ? (
          <span className="inline-flex items-center gap-1.5 text-sm">
            <ZoneSwatch colour={v.op_zone.colour_hex} code={v.op_zone.code} />
            {pickLang(rec(v.op_zone), 'name', lang)}
          </span>
        ) : null}
        {garage ? (
          <span className="text-sm text-muted">
            {tf('detail.ward', { n: n(garage.ward_number) })}
          </span>
        ) : null}
        {ownerIsDriver ? <StatusChip variant="good">{t('badge.ownerDriver')}</StatusChip> : null}
        {garage?.owner_is_vehicle_owner ? (
          <StatusChip variant="good">{t('badge.garageOwnerIsOwner')}</StatusChip>
        ) : null}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title={t('sections.vehicle')}>
          <dl className="m-0 grid gap-3 sm:grid-cols-2">
            <Field label={tf('detail.chassis')} value={v.chassis_no} />
            <Field label={tf('detail.motor')} value={v.motor_no} />
            <Field label={tf('detail.controller')} value={v.controller_no} />
            <Field label={tf('detail.capacity')} value={n(v.passenger_capacity)} />
            <Field label={tf('detail.colour')} value={v.body_colour} />
            <Field
              label={tf('detail.year')}
              value={v.manufacture_year ? n(v.manufacture_year).replace(/,/g, '') : ''}
            />
            <Field label={tf('detail.insurance')} value={v.insurance_policy_no} />
            <Field
              label={tf('detail.battery')}
              value={[
                v.battery_type
                  ? tf(`battery.types.${v.battery_type}`, { defaultValue: v.battery_type })
                  : '',
                v.battery_count ? n(v.battery_count) : '',
              ]
                .filter(Boolean)
                .join(' × ')}
            />
          </dl>
        </Section>

        <Section title={tf('battery.title')}>
          <BatteryHistory vehicleId={v.id} />
        </Section>

        <VehicleRegistration vehicleId={v.id} />
        <VehicleFitness vehicleId={v.id} />
        <DuesBlock dues={profile.dues as DuesBlockData | null} />

        <Section title={t('sections.owner')}>
          {owner ? (
            <>
              <p className="m-0">
                <RecordLink to={`/owners/${owner.person_id}`} className="font-semibold">
                  {pickLang(rec(owner), 'name', lang)}
                </RecordLink>{' '}
                <span className="text-xs text-muted">
                  {owner.owner_no ? `${owner.owner_no} · ` : ''}
                  {tf('detail.since', { date: formatDate(owner.since, lang) })} ·{' '}
                  {t('owner.vehicleCount', {
                    count: owner.vehicle_count,
                    n: n(owner.vehicle_count),
                  })}
                </span>
              </p>
              <PersonFacts p={owner} family={false} />
            </>
          ) : (
            <p className="m-0 text-sm text-muted">—</p>
          )}
        </Section>

        <Section
          title={t('sections.garage')}
          actions={
            <Can perm="vehicle.manage">
              <Button size="sm" variant="outline" onClick={() => setGarageOpen(true)}>
                {tf('detail.assignGarage')}
              </Button>
            </Can>
          }
        >
          {garage ? (
            <>
              <p className="m-0">
                <strong>{garage.garage_no}</strong> · {pickLang(rec(garage), 'name', lang)} ·{' '}
                {tf('detail.ward', { n: n(garage.ward_number) })}
                {garage.has_charging ? ` · ${t('garage.charging')}` : ''}
              </p>
              <BaseMap label={t('garage.map')} className="h-48 print:hidden">
                <CircleMarker
                  center={[garage.location.lat, garage.location.lon]}
                  radius={9}
                  pathOptions={{ color: v.op_zone?.colour_hex ?? '#0b6b4f' }}
                />
              </BaseMap>
            </>
          ) : (
            <p className="m-0 text-sm text-muted">{tf('detail.noGarage')}</p>
          )}
        </Section>
      </div>

      <Section
        title={t('sections.drivers')}
        actions={
          <Can perm="vehicle.manage">
            <Button size="sm" variant="outline" onClick={() => setDriverOpen(true)}>
              {tf('detail.assignDriver')}
            </Button>
          </Can>
        }
      >
        {profile.drivers.length === 0 ? (
          <p className="m-0 text-sm text-muted">{tf('detail.noDrivers')}</p>
        ) : (
          <div className="grid gap-4">
            {profile.drivers.map((d) => (
              <div
                key={d.assignment_id}
                className="grid gap-2 border-t border-line pt-3 first:border-0 first:pt-0"
              >
                <p className="m-0 flex flex-wrap items-center gap-2">
                  <StatusChip variant="neutral">{tf(`shift.${d.shift}`)}</StatusChip>
                  {d.driver_no ? (
                    <RecordLink to={`/drivers/${d.person_id}`} className="font-semibold">
                      {pickLang(rec(d), 'name', lang)}
                    </RecordLink>
                  ) : (
                    <span className="font-semibold">{pickLang(rec(d), 'name', lang)}</span>
                  )}
                  <span className="text-xs text-muted">{d.driver_no ?? t('driver.noProfile')}</span>
                  {d.driver_is_owner ? (
                    <StatusChip variant="good">{t('badge.ownerDriver')}</StatusChip>
                  ) : null}
                  <Can perm="vehicle.manage">
                    <Button
                      size="sm"
                      variant="ghost"
                      className="ms-auto print:hidden"
                      onClick={() => setEnding(d.assignment_id)}
                    >
                      {tf('detail.endAssignment')}
                    </Button>
                  </Can>
                </p>
                <PersonFacts p={d} />
              </div>
            ))}
          </div>
        )}
      </Section>

      <Can perm={['ride.view', 'ride.manage_drivers', 'application.create_counter']}>
        <ConsentList
          vehicleId={v.id}
          portal="officer"
          canEnd={access.hasAny('ride.manage_drivers', 'application.create_counter')}
        />
      </Can>

      <Section title={t('sections.photos')}>
        {profile.chassis ? (
          <>
            <p className="m-0 mb-2 flex flex-wrap items-center gap-2 text-sm">
              <StatusChip variant={profile.chassis.origin === 'MASTER' ? 'good' : 'warning'}>
                {t(`chassis.origin.${profile.chassis.origin}`)}
              </StatusChip>
              {profile.chassis.edits.length > 0 ? (
                <StatusChip variant="warning">{t('chassis.edited')}</StatusChip>
              ) : null}
            </p>
            <h3 className="m-0 mb-2 text-sm font-semibold">{t('photo.manufacturer')}</h3>
            <DocumentGallery
              items={profile.chassis.photos.map((p) => ({
                fileId: p.file,
                label: tf(`chassis.photoViews.${p.view}`, { defaultValue: p.view }),
              }))}
              empty={t('photo.manufacturerNone')}
            />
          </>
        ) : null}
        <h3 className="m-0 mt-4 mb-2 text-sm font-semibold">{t('photo.ownerProvided')}</h3>
        <PhotoGrid vehicleId={v.id} photos={profile.photos as unknown as VehiclePhoto[]} />
        <h3 className="m-0 mt-4 mb-2 text-sm font-semibold">{t('sections.documents')}</h3>
        <ProfileDocuments docs={profile.documents} />
      </Section>

      <Section title={t('sections.applications')}>
        {profile.applications.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('applications.none')}</p>
        ) : (
          <ul className="m-0 grid list-none gap-1 p-0">
            {profile.applications.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-2">
                <RecordLink to={a.link} className="font-semibold">
                  {a.application_no || ta('list.noNumber')}
                </RecordLink>
                <StatusChip variant="neutral">{ta(`state.${a.state}`, a.state)}</StatusChip>
                <span className="text-xs text-muted">{formatDate(a.created_at, lang)}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <History id={v.id} />

      <AssignDriverDialog vehicleId={v.id} open={driverOpen} onClose={() => setDriverOpen(false)} />
      <AssignGarageDialog vehicleId={v.id} open={garageOpen} onClose={() => setGarageOpen(false)} />
      {ending ? (
        <ConfirmDialog
          open
          requireReason
          title={tf('assign.endTitle')}
          confirmLabel={tf('assign.endConfirm')}
          onCancel={() => setEnding(null)}
          onConfirm={(reason) => {
            const assignment = ending
            setEnding(null)
            actions.endAssignment
              .mutateAsync({ assignment, reason })
              .then(() => toast.success(tf('assign.ended')))
              .catch((e: unknown) => toast.error(apiError(e)))
          }}
        />
      ) : null}
      <EnforcementHistory subject={{ vehicle: v.id }} />
    </div>
  )
}

export default function VehicleProfilePage() {
  const { t } = useTranslation('fleet')
  const apiError = useApiError()
  const { id } = useParams()
  const q = useVehicleProfile(id)
  if (q.isLoading) return <LoadingState />
  if (q.isError || !q.data)
    return (
      <ErrorState
        message={q.isError ? apiError(q.error) : t('detail.notFound')}
        onRetry={() => void q.refetch()}
      />
    )
  return <Profile profile={q.data} />
}
